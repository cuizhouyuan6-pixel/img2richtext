# -*- coding: utf-8 -*-
"""
富文本转换器 V2.0 —— 图形界面

界面是 ui/ 里的网页（HTML/CSS/JS），用系统自带的 WebView2 显示（pywebview）；转换都在本机用
img2richtext.py 完成，不联网、不上传。

运行:
  python img2richtext_gui.py              打开窗口
  python img2richtext_gui.py --browser    没有 WebView2 时，改用系统浏览器打开（只监听本机 127.0.0.1）
依赖: Pillow、pywebview
"""
import base64
import io
import json
import os
import secrets
import sys
import tempfile
import threading
from collections import OrderedDict
from pathlib import Path

import img2richtext as core
from PIL import Image

FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
RES_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR)) if FROZEN else APP_DIR
CONFIG_PATH = APP_DIR / "img2richtext_config.json"
TITLE = "富文本转换器"
FILE_TYPES = ("图片 (*.png;*.jpg;*.jpeg;*.bmp;*.webp;*.gif)", "所有文件 (*.*)")


# ---------------------------------------------------------------- 配置

def default_config():
    return {
        "version": 2, "mode": "general", "theme": "indigo", "preview_bg": "checker",
        "ui_scale": 100, "window": {"w": 0, "h": 0, "max": False},
        "outdir": "", "preview": True,
        "general": dict(core.GENERAL_DEFAULTS), "hint": dict(core.HINT_DEFAULTS),
    }


def load_config():
    """读配置。V1.2 的配置（只有 cols、rows、nobg、bg_th 这些键）会按原意思迁移过来。"""
    cfg = default_config()
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return cfg
    if not isinstance(raw, dict):
        return cfg
    g = cfg["general"]
    # V1.2 的键一直写在最外层：新版也照样写一份，两个版本都读得懂
    for key in ("cols", "rows", "size", "lineheight", "voffset"):
        if isinstance(raw.get(key), (int, float)) and not isinstance(raw.get(key), bool):
            g[key] = raw[key]
    for key in ("stream", "ratio_lock"):
        if key in raw:
            g[key] = bool(raw[key])
    if raw.get("version", 1) < 2:
        if raw.get("nobg", True):
            g["bg_mode"], g["bg_color"] = "color", "#000000"
            g["bg_tol"] = max(0, int(raw.get("bg_th", 64)) - 1)
        else:
            g["bg_mode"] = "off"
    else:
        for name in ("general", "hint"):
            if isinstance(raw.get(name), dict):
                for key, value in raw[name].items():
                    if key in cfg[name] and type(value) in (type(cfg[name][key]), int, float):
                        cfg[name][key] = value
        for key in ("mode", "theme", "preview_bg"):
            if isinstance(raw.get(key), str):
                cfg[key] = raw[key]
        if isinstance(raw.get("ui_scale"), (int, float)):
            cfg["ui_scale"] = max(50, min(200, int(raw["ui_scale"])))
        if isinstance(raw.get("window"), dict):
            for key in ("w", "h"):
                if isinstance(raw["window"].get(key), (int, float)):
                    cfg["window"][key] = int(raw["window"][key])
            cfg["window"]["max"] = bool(raw["window"].get("max"))
    if isinstance(raw.get("outdir"), str):
        cfg["outdir"] = raw["outdir"]
    if "preview" in raw:
        cfg["preview"] = bool(raw["preview"])
    return cfg


def save_config(cfg):
    g = cfg["general"]
    data = OrderedDict()
    # 最外层这几项是 V1.2 认识的键，保留它们，旧程序还能读同一个文件
    for key in ("cols", "rows", "size", "lineheight"):
        data[key] = g[key]
    data["bg_th"] = int(g["bg_tol"]) + 1
    data["voffset"] = g["voffset"]
    data["nobg"] = g["bg_mode"] != "off"
    data["stream"] = g["stream"]
    data["preview"] = cfg["preview"]
    data["ratio_lock"] = g["ratio_lock"]
    data["outdir"] = cfg["outdir"]
    data["version"] = 2
    for key in ("mode", "theme", "preview_bg", "ui_scale", "window", "general", "hint"):
        data[key] = cfg[key]
    try:
        CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- 界面要调的接口

def _data_url(img, fmt="PNG", **kw):
    buf = io.BytesIO()
    img.save(buf, fmt, **kw)
    mime = "image/png" if fmt == "PNG" else "image/jpeg"
    return "data:%s;base64,%s" % (mime, base64.b64encode(buf.getvalue()).decode("ascii"))


class Api:
    """界面里的 JS 通过 call('方法名', ...) 调这些方法；返回值都是能转成 JSON 的东西。"""

    def __init__(self):
        self._lock = threading.RLock()
        self._items = OrderedDict()          # id -> dict(path, name, size, uploaded)
        self._images = OrderedDict()         # id -> RGBA 图，最近用过的几张
        self._analyses = OrderedDict()       # (id, 分析参数) -> Analysis
        self._next = 1
        self._window = None
        self._cfg = load_config()
        self._upload_dir = None
        self._maximized = False

    # ---- 启动

    def state(self):
        return {
            "version": core.VERSION, "config": self._cfg, "limit": core.HINT_LIMIT,
            "levels": list(core.LEVEL_CHOICES), "aspects": list(core.ASPECTS),
            "desktop": self._window is not None,
            "defaults": {"general": dict(core.GENERAL_DEFAULTS), "hint": dict(core.HINT_DEFAULTS)},
            "canvas": {"height": core.CANVAS_HEIGHT, "display": core.DISPLAY_WIDTH, "aspects": dict(core.ASPECTS)},
            "items": [self._public(i) for i in self._items],
        }

    def save_config(self, cfg):
        with self._lock:
            base = default_config()
            for key in ("mode", "theme", "preview_bg", "outdir"):
                if isinstance(cfg.get(key), str):
                    base[key] = cfg[key]
            base["preview"] = bool(cfg.get("preview", True))
            if isinstance(cfg.get("ui_scale"), (int, float)):
                base["ui_scale"] = max(50, min(200, int(cfg["ui_scale"])))
            base["window"] = dict(self._cfg.get("window") or base["window"])     # 窗口大小只由程序自己记
            for name in ("general", "hint"):
                for key, value in (cfg.get(name) or {}).items():
                    if key in base[name]:
                        base[name][key] = value
            self._cfg = base
            return save_config(base)

    # ---- 窗口

    def window_size(self, width, height):
        """把窗口调到预设大小（放不下时按屏幕缩小），并挪回屏幕中间。"""
        if self._window is None:
            return False
        sw, sh = screen_size()
        w, h = min(int(width), sw), min(int(height), sh - 48)
        try:
            self._window.restore()
            self._window.resize(w, h)
            self._window.move(max(0, (sw - w) // 2), max(0, (sh - 48 - h) // 2))
            return True
        except Exception:
            return False

    def window_max(self):
        if self._window is None:
            return False
        try:
            self._window.maximize()
            return True
        except Exception:
            return False

    def _remember_window(self):
        """关窗口时记下大小，下次照这个开。"""
        w = self._window
        if w is None:
            return
        try:
            with self._lock:
                win = self._cfg.setdefault("window", {})
                win["max"] = bool(self._maximized)
                if not self._maximized and w.width > 200 and w.height > 200:
                    win["w"], win["h"] = int(w.width), int(w.height)
                save_config(self._cfg)
        except Exception:
            pass

    # ---- 图片列表

    def _public(self, item_id):
        it = self._items[item_id]
        return {"id": item_id, "name": it["name"], "w": it["size"][0], "h": it["size"][1], "thumb": it["thumb"],
                "folder": "" if it["uploaded"] else str(Path(it["path"]).parent)}

    def _add(self, path, uploaded=False, name=None):
        path = str(path)
        for item_id, it in self._items.items():
            if it["path"] == path:
                return None
        with Image.open(path) as im:
            size = im.size
            thumb = im.convert("RGBA")
            thumb.thumbnail((72, 72), Image.LANCZOS)
        item_id = "i%d" % self._next
        self._next += 1
        self._items[item_id] = {"path": path, "name": name or Path(path).name, "size": size, "uploaded": uploaded,
                                "thumb": _data_url(thumb)}
        return item_id

    def add_paths(self, paths):
        """加图片或文件夹（文件夹只取里面一层的图片）。返回新加进来的条目和读不了的文件名。"""
        added, failed = [], []
        with self._lock:
            files = []
            for p in paths or []:
                p = Path(p)
                if p.is_dir():
                    files += sorted(f for f in p.iterdir() if f.suffix.lower() in core.EXTS)
                elif p.suffix.lower() in core.EXTS:
                    files.append(p)
            for f in files:
                try:
                    item_id = self._add(f)
                    if item_id:
                        added.append(self._public(item_id))
                except Exception:
                    failed.append(f.name)
        return {"added": added, "failed": failed}

    def upload(self, name, data):
        """浏览器模式下没有文件路径：把文件内容传过来，存到临时文件夹再加进列表。"""
        with self._lock:
            if self._upload_dir is None:
                self._upload_dir = tempfile.mkdtemp(prefix="img2richtext-")
            safe = Path(name).name or "image.png"
            if Path(safe).suffix.lower() not in core.EXTS:
                return {"added": [], "failed": [safe]}
            target = Path(self._upload_dir) / safe
            n = 1
            while target.exists():
                target = Path(self._upload_dir) / ("%s_%d%s" % (Path(safe).stem, n, Path(safe).suffix))
                n += 1
            target.write_bytes(base64.b64decode(data.split(",", 1)[-1]))
            try:
                item_id = self._add(target, uploaded=True, name=safe)
                return {"added": [self._public(item_id)] if item_id else [], "failed": []}
            except Exception:
                return {"added": [], "failed": [safe]}

    def pick_files(self):
        if self._window is None:
            return {"added": [], "failed": []}
        import webview
        picked = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True, file_types=FILE_TYPES)
        return self.add_paths(list(picked or []))

    def pick_folder(self):
        if self._window is None:
            return {"added": [], "failed": []}
        import webview
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return self.add_paths(list(picked or []))

    def pick_outdir(self):
        if self._window is None:
            return ""
        import webview
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return str(picked[0]) if picked else ""

    def remove(self, ids):
        with self._lock:
            for item_id in ids or []:
                self._items.pop(item_id, None)
                self._images.pop(item_id, None)
                for key in [k for k in self._analyses if k[0] == item_id]:
                    del self._analyses[key]
        return True

    # ---- 转换

    def _image(self, item_id):
        img = self._images.get(item_id)
        if img is None:
            img = core.open_image(self._items[item_id]["path"])
            self._images[item_id] = img
            while len(self._images) > 4:
                self._images.popitem(last=False)
        else:
            self._images.move_to_end(item_id)
        return img

    def _options(self, item_id, mode, opt):
        o = dict(core.HINT_DEFAULTS if mode == "hint" else core.GENERAL_DEFAULTS)
        for key, value in (opt or {}).items():
            if key in o and value is not None:
                o[key] = value
        o["cols"] = max(1, min(600, int(o["cols"])))
        o["rows"] = max(1, min(600, int(o["rows"])))
        o["bg_color"] = core.hex_colour(core.parse_colour(o["bg_color"]))
        if o["ratio_lock"]:
            aspect = float(o.get("cell_aspect", 1.0)) if mode == "general" else 1.0
            o["rows"] = max(1, min(600, core.locked_rows(o["cols"], self._items[item_id]["size"], aspect or 1.0)))
        return o

    def _analysis(self, item_id, o):
        key = (item_id,) + core.analysis_key(o)
        an = self._analyses.get(key)
        if an is None:
            an = core.analyse(self._image(item_id), o["cols"], o["rows"], o["bg_mode"], core.parse_colour(o["bg_color"]),
                              o["bg_tol"], o["bg_inner"])
            self._analyses[key] = an
            while len(self._analyses) > 8:
                self._analyses.popitem(last=False)
        else:
            self._analyses.move_to_end(key)
        return an

    def _convert(self, item_id, mode, opt):
        o = self._options(item_id, mode, opt)
        kw = {k: v for k, v in o.items() if k not in ("ratio_lock", "cell_aspect", "budget")}
        return o, core.convert_image(None, mode, analysis=self._analysis(item_id, o), **kw)

    def render(self, item_id, mode, opt):
        """转一张图给界面看：结果图（每格一个像素）、统计、校验、富文本的开头。"""
        with self._lock:
            if item_id not in self._items:
                return {"error": "图片已经不在列表里"}
            try:
                o, res = self._convert(item_id, mode, opt)
            except Exception as e:
                return {"error": "转换失败：%s" % e}
            out = {
                "id": item_id, "mode": mode, "cols": res.cols, "rows": res.rows, "png": _data_url(core.cells_image(res.cells)),
                "stats": res.stats, "ok": res.ok, "problems": res.problems, "head": res.text[:2600], "length": len(res.text),
                "bg_colour": core.hex_colour(res.bg_colour) if res.bg_colour else None,
            }
            if res.layout is not None:
                lay = res.layout
                out["layout"] = {"pixel": lay.pixel, "font": lay.font, "width": lay.width, "height": lay.height,
                                 "left": lay.screen_left, "top": lay.top, "screen": lay.screen_width}
            return out

    def costs(self, item_id, mode, opt):
        """每一档颜色精度要多少字节。"""
        with self._lock:
            if item_id not in self._items:
                return []
            try:
                o = self._options(item_id, mode, opt)
                return core.level_costs(self._analysis(item_id, o), mode, o)
            except Exception:
                return []

    def source(self, item_id):
        """原图（长边最多 1100 像素），给「原图」页和取色用。"""
        with self._lock:
            if item_id not in self._items:
                return None
            img = self._image(item_id).copy()
            img.thumbnail((1100, 1100), Image.LANCZOS)
            return {"url": _data_url(img), "w": img.width, "h": img.height}

    def pick_colour(self, item_id, u, v):
        """原图上 (u, v)（0–1）那一点的颜色。"""
        with self._lock:
            if item_id not in self._items:
                return None
            img = self._image(item_id)
            x = max(0, min(img.width - 1, int(float(u) * img.width)))
            y = max(0, min(img.height - 1, int(float(v) * img.height)))
            r, g, b, a = img.getpixel((x, y))
            return "" if a < 16 else core.hex_colour((r, g, b))      # 点到透明的地方返回空

    def copy(self, item_id, mode, opt, form="text"):
        """复制富文本到剪贴板。form='csharp' 时复制成 C# 字符串。"""
        with self._lock:
            if item_id not in self._items:
                return {"ok": False}
            try:
                _, res = self._convert(item_id, mode, opt)
            except Exception as e:
                return {"ok": False, "error": str(e)}
            text = core.csharp_literal(res.text) if form == "csharp" else res.text
            return {"ok": core.copy_to_clipboard(text), "bytes": res.stats["bytes"], "chars": len(text)}

    def _outdir(self, item_id, outdir):
        outdir = (outdir or "").strip()
        if not outdir and self._items[item_id]["uploaded"]:
            outdir = str(APP_DIR / "输出")
        return outdir

    def save(self, item_id, mode, opt, outdir="", preview=True):
        """把一张图写到输出文件夹：<输出>/<图片名>/<图片名>.txt 和预览图。"""
        with self._lock:
            if item_id not in self._items:
                return {"ok": False, "error": "图片已经不在列表里"}
            it = self._items[item_id]
            try:
                o, res = self._convert(item_id, mode, opt)
                source = Path(it["path"]).with_name(it["name"]) if it["uploaded"] else it["path"]
                folder, txt, png = core.output_paths(source, self._outdir(item_id, outdir), mode)
                folder.mkdir(parents=True, exist_ok=True)
                txt.write_text(res.text, encoding="utf-8")
                if preview:
                    aspect = float(o.get("cell_aspect", 1.0)) if mode == "general" else 1.0
                    core.preview_image(res.cells, aspect or 1.0).save(png)
            except Exception as e:
                return {"ok": False, "error": str(e)}
            it["folder"] = str(folder)
            return {"ok": res.ok, "problems": res.problems, "bytes": res.stats["bytes"], "cols": res.cols, "rows": res.rows,
                    "folder": str(folder), "file": txt.name}

    def open_folder(self, item_id=None, outdir=""):
        """打开这张图的输出文件夹；还没转过就打开输出目录。"""
        with self._lock:
            target = None
            it = self._items.get(item_id) if item_id else None
            if it and it.get("folder") and Path(it["folder"]).is_dir():
                target = it["folder"]
            elif (outdir or "").strip() and Path(outdir.strip()).is_dir():
                target = outdir.strip()
            elif (APP_DIR / "输出").is_dir():
                target = str(APP_DIR / "输出")
        if not target:
            return False
        try:
            os.startfile(target)
            return True
        except Exception:
            return False


# ---------------------------------------------------------------- 页面

def build_page(token=""):
    """把 ui/ 里的三个文件拼成一个网页，不用另起服务器，也不依赖文件路径。"""
    ui = RES_DIR / "ui"
    html = (ui / "index.html").read_text(encoding="utf-8")
    css = (ui / "styles.css").read_text(encoding="utf-8")
    js = (ui / "app.js").read_text(encoding="utf-8")
    html = html.replace("/*__CSS__*/", css).replace("/*__JS__*/", js.replace("</script", "<\\/script"))
    return html.replace("%%TOKEN%%", token)


# ---------------------------------------------------------------- 桌面窗口（WebView2）

def screen_size():
    """主屏幕的可用大小（按系统缩放后的逻辑像素）。读不到时当成 1920×1080。"""
    try:
        import webview
        s = webview.screens[0]
        if s.width > 0 and s.height > 0:
            return int(s.width), int(s.height)
    except Exception:
        pass
    return 1920, 1080


def initial_window(cfg):
    """
    开窗口时的大小：上次关掉时的大小优先；第一次按屏幕挑——
    大屏（≥1700 宽）1440×920，1080p 加缩放一类的中等屏幕占屏幕的 86%，小屏幕不小于 960×600。
    """
    sw, sh = screen_size()
    win = cfg.get("window") or {}
    w, h = int(win.get("w") or 0), int(win.get("h") or 0)
    if w < 600 or h < 400:
        w, h = min(1440, round(sw * .86)), min(920, round(sh * .86))
    w, h = max(960, min(w, sw)), max(600, min(h, sh - 40))
    return w, h, bool(win.get("max"))


def run_window(api):
    import webview
    from webview.dom import DOMEventHandler

    width, height, maximized = initial_window(api._cfg)
    window = webview.create_window(TITLE, html=build_page(), js_api=api, width=width, height=height, min_size=(960, 600),
                                   background_color="#F8F9FB", text_select=True, maximized=maximized)
    api._window = window
    api._maximized = maximized

    def set_max(value):
        api._maximized = value
    window.events.maximized += lambda: set_max(True)
    window.events.restored += lambda: set_max(False)
    window.events.closing += api._remember_window

    def on_drop(event):
        files = (event.get("dataTransfer") or {}).get("files") or []
        paths = [f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")]
        if paths:
            result = api.add_paths(paths)
            window.evaluate_js("window.app && window.app.onAdded(%s)" % json.dumps(result, ensure_ascii=False))

    def on_loaded():
        nothing = DOMEventHandler(lambda e: None, True, True)
        window.dom.document.events.dragenter += nothing
        window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True, debounce=500)
        window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)

    window.events.loaded += on_loaded
    webview.start()


# ---------------------------------------------------------------- 浏览器模式（备用）

def run_browser(api, port=0, token=None, open_browser=True):
    """只在本机 127.0.0.1 上起一个小服务器，用系统浏览器打开界面。接口要带启动时生成的口令才能调。"""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import webbrowser

    token = token or secrets.token_urlsafe(18)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.split("?")[0] == "/" and ("t=" + token) in self.path:
                self._send(200, build_page(token).encode("utf-8"), "text/html; charset=utf-8")
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            name = self.path.rsplit("/", 1)[-1]
            host = (self.headers.get("Host") or "").split(":")[0]
            if (not self.path.startswith("/api/") or name.startswith("_") or self.headers.get("X-Token") != token
                    or host not in ("127.0.0.1", "localhost") or not callable(getattr(api, name, None))):
                self._send(403, b"forbidden", "text/plain")
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                args = json.loads(self.rfile.read(length).decode("utf-8") or "[]")
                result = getattr(api, name)(*args)
                self._send(200, json.dumps(result, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            except Exception as e:
                self._send(500, json.dumps({"error": str(e)}, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = "http://127.0.0.1:%d/?t=%s" % (server.server_address[1], token)
    print("界面地址（只在本机能打开）: " + url, flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def main():
    args = sys.argv[1:]
    api = Api()
    if "--browser" in args or "--serve" in args:
        port = token = None
        for a in args:
            if a.startswith("--port="):
                port = int(a.split("=", 1)[1])
            elif a.startswith("--token="):
                token = a.split("=", 1)[1]
        run_browser(api, port or 0, token, open_browser="--serve" not in args)
        return
    try:
        run_window(api)
    except Exception as e:
        # 没有 WebView2，或者窗口起不来：退回浏览器模式
        api._window = None
        print("窗口打不开（%s），改用浏览器。" % e, flush=True)
        run_browser(api)


if __name__ == "__main__":
    main()
