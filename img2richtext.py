# -*- coding: utf-8 -*-
"""
富文本转换器 V2.0 —— 图片转 TextMeshPro 富文本像素画（核心 + 命令行）

两种模式：
  通用图片  general  按字号、行高排版，每格一个 █，每行等宽；任何用 TextMeshPro 的地方都能贴。
  hint图标  hint     给 SCP:SL 的 Hint 用：每行单独定位（line-height 0 + voffset），mspace 固定格宽，
                     透明的地方用 <space> 跳过，不占字节；位置按 1080 高的画布给。

用法:
  python img2richtext.py 图片 [图片2 ...] [选项]
  python img2richtext.py --dir 图片文件夹 [选项]

常用选项（完整列表见 --help）:
  --mode general|hint   模式（默认 general）
  --cols N --rows N     网格
  --bg off|auto|#RRGGBB 去背景：关 / 自动取边缘颜色 / 指定颜色；--bg-tol 容差
  --nobg --bg-th N      旧写法：去掉和边缘连通的深色背景（等于 --bg #000000 --bg-tol N-1）
  --soft 0|1|3          边缘半透明档数（0 关）
  --levels N --gray     每通道颜色档数（2–16）；灰度
  --legacy              完全按 V1.2 的写法输出（逐字节相同）

输出:
  每张图片一个文件夹，里面是同名 .txt（hint 模式是 .hint.txt）和可选的预览图。
  控制台打印 UTF-8 字节数、色块数和回读校验结果。SCP:SL 单条 Hint 上限 65534 字节。
"""
import argparse
import re
import sys
from collections import OrderedDict, deque
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageOps
except ImportError:
    sys.exit("需要 Pillow: pip install Pillow")

VERSION = "2.0"
EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif"}

SUB = 4                       # 每格按 SUB×SUB 个子像素统计覆盖率
FILL_GENERAL = "█"
FILL_HINT = "■"
HINT_LIMIT = 65534            # SCP:SL 单条 Hint 的字节上限
COLOUR_STACK = 15             # TextMeshPro 记得住的颜色层数，结尾最多补这么多个 </color>
LEVEL_CHOICES = (2, 3, 4, 6, 8, 16)

# SCP:SL Hint 画布（在游戏里校准过的值）
CANVAS_HEIGHT = 1080.0        # 画布高
BASELINE_ZERO = 700.0         # 加了首尾占位行以后，voffset 0 的基线离屏幕顶的距离
DISPLAY_WIDTH = 1200.0        # 文字区宽度，水平居中
EDGE_RATIO = 0.82             # ■ 的边长 ÷ 字号
CENTER_RATIO = 0.38           # ■ 的中心在基线上方多少个字号
PIXEL_OVERLAP = 1.15          # 像素放大一点互相压住，任何分辨率下都不露缝
ANCHOR_TOP = "<line-height=0><voffset=9999>P</voffset>"
ANCHOR_BOTTOM = "<line-height=0><voffset=-9999>P</voffset>"
ASPECTS = OrderedDict((("16:9", 16 / 9), ("16:10", 16 / 10), ("21:9", 21 / 9), ("4:3", 4 / 3), ("5:4", 5 / 4)))

GENERAL_DEFAULTS = dict(
    cols=50, rows=50, ratio_lock=False, size=5, lineheight=50, voffset=0, stream=True, long_tags=False,
    cell_aspect=1.0, bg_mode="off", bg_color="#000000", bg_tol=63, bg_inner=False, soft=1, levels=16, gray=False)
HINT_DEFAULTS = dict(
    cols=96, rows=96, ratio_lock=True, width=137, anchor="left", x=96, y=590, aspect="16:9", anchors=True,
    budget=HINT_LIMIT, bg_mode="auto", bg_color="#FFFFFF", bg_tol=40, bg_inner=False, soft=1, levels=16, gray=False)


# ---------------------------------------------------------------- 小工具

def fine(value):
    """最多两位小数，去掉多余的 0（和插件里的 Fine 一样）。"""
    text = ("%.2f" % value).rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def parse_colour(text):
    """'#RRGGBB' / 'RRGGBB' / '#RGB' → (r, g, b)。"""
    h = str(text).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6 or re.fullmatch(r"[0-9A-Fa-f]{6}", h) is None:
        raise ValueError("颜色要写成 #RRGGBB：%r" % (text,))
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def hex_colour(rgb):
    return "#%02X%02X%02X" % tuple(rgb)


def open_image(path):
    """读图：按 EXIF 方向转正，动图取第一帧，统一成 RGBA。"""
    img = Image.open(path)
    try:
        img.seek(0)
    except (EOFError, AttributeError):
        pass
    img = ImageOps.exif_transpose(img)
    return img.convert("RGBA")


def locked_rows(cols, image_size, cell_aspect=1.0):
    """锁定长宽比时，按列数算行数。cell_aspect 是一格的宽 ÷ 高。"""
    w, h = image_size
    if w <= 0 or h <= 0:
        return max(1, cols)
    return max(1, round(cols * cell_aspect * h / w))


# ---------------------------------------------------------------- 分析：覆盖率和平均色

def flood_from_edges(candidates):
    """candidates: 'L' 图，255 表示可以算背景。返回和图片边缘连通的那部分（'L'，255 = 背景）。"""
    w, h = candidates.size
    W, H = w + 2, h + 2
    padded = Image.new("L", (W, H), 255)      # 外面套一圈，从角上灌一次就到了四条边
    padded.paste(candidates, (1, 1))
    todo = bytearray(padded.tobytes())        # 255 = 还没灌到的候选
    out = bytearray(W * H)
    stack = [0]
    while stack:
        i = stack.pop()
        if not todo[i]:
            continue
        row0 = i - i % W
        row1 = row0 + W
        left = todo.rfind(0, row0, i)
        left = row0 if left < 0 else left + 1
        right = todo.find(0, i, row1)
        if right < 0:
            right = row1
        n = right - left
        todo[left:right] = bytes(n)
        out[left:right] = b"\xff" * n
        for other in (row0 - W, row0 + W):
            if other < 0 or other >= W * H:
                continue
            a, b = other + left - row0, other + right - row0
            p = todo.find(255, a, b)
            while p >= 0:
                stack.append(p)
                q = todo.find(0, p, b)
                if q < 0:
                    break
                p = todo.find(255, q, b)
    return Image.frombytes("L", (W, H), bytes(out)).crop((1, 1, W - 1, H - 1))


def edge_colour(img):
    """图片四条边上最常见的颜色（按每通道 32 档归并后取平均）。边上大多是透明时返回 None。"""
    w, h = img.size
    px = img.load()
    border = [px[x, y] for x in range(w) for y in (0, h - 1)] + [px[x, y] for y in range(1, h - 1) for x in (0, w - 1)]
    solid = [p for p in border if p[3] >= 128]
    if len(solid) * 2 < len(border):
        return None
    buckets = {}
    for r, g, b, _ in solid:
        key = (r >> 3, g >> 3, b >> 3)
        s = buckets.get(key)
        if s is None:
            buckets[key] = [1, r, g, b]
        else:
            s[0] += 1
            s[1] += r
            s[2] += g
            s[3] += b
    n, r, g, b = max(buckets.values(), key=lambda s: s[0])
    return round(r / n), round(g / n), round(b / n)


def _values(img):
    """单通道图的像素值列表（新旧 Pillow 的函数名不一样）。"""
    flat = getattr(img, "get_flattened_data", None)
    return list(flat() if flat else img.getdata())


class Analysis:
    """一张图在某个网格下的中间结果：每格的覆盖率（0–1）和前景平均色（0–255）。"""
    __slots__ = ("cols", "rows", "cover", "red", "green", "blue", "bg_colour")

    def __init__(self, cols, rows, cover, red, green, blue, bg_colour):
        self.cols, self.rows = cols, rows
        self.cover, self.red, self.green, self.blue = cover, red, green, blue
        self.bg_colour = bg_colour        # 实际用来去背景的颜色，None 表示没去


def analyse(img, cols, rows, bg_mode="off", bg_color=(0, 0, 0), bg_tol=31, bg_inner=False):
    """
    把图片缩到 cols×rows 格，每格 SUB×SUB 个子像素。
    bg_mode: off 不去背景；color 去掉 bg_color（每通道相差不超过 bg_tol）；auto 用图片边缘最常见的颜色。
    默认只去和图片边缘连通的那部分；bg_inner 为真时，图里面被围住的同色区域也去掉。
    图片自带的透明度始终算数。
    """
    cols, rows = max(1, int(cols)), max(1, int(rows))
    big = img.resize((cols * SUB, rows * SUB), Image.LANCZOS)
    r, g, b, a = big.split()
    weight = a
    used = None
    if bg_mode in ("color", "auto"):
        used = edge_colour(big) if bg_mode == "auto" else tuple(bg_color)
        if used is not None:
            diff = ImageChops.difference(big.convert("RGB"), Image.new("RGB", big.size, used))
            dr, dg, db = diff.split()
            tol = max(0, min(255, int(bg_tol)))
            near = ImageChops.lighter(ImageChops.lighter(dr, dg), db).point(lambda v: 255 if v <= tol else 0)
            near = ImageChops.lighter(near, a.point(lambda v: 255 if v < 128 else 0))
            background = near if bg_inner else flood_from_edges(near)
            weight = ImageChops.multiply(a, ImageChops.invert(background))
    size = (cols, rows)
    cover = _values(weight.convert("F").resize(size, Image.BOX))
    chans = [_values(ImageChops.multiply(c, weight).convert("F").resize(size, Image.BOX)) for c in (r, g, b)]
    red, green, blue = [], [], []
    for i, c in enumerate(cover):
        if c <= 0.5:
            cover[i] = 0.0
            red.append(0.0)
            green.append(0.0)
            blue.append(0.0)
            continue
        k = 255.0 / c
        red.append(min(255.0, chans[0][i] * k))
        green.append(min(255.0, chans[1][i] * k))
        blue.append(min(255.0, chans[2][i] * k))
        cover[i] = c / 255.0
    return Analysis(cols, rows, cover, red, green, blue, used)


# ---------------------------------------------------------------- 量化：每格一个 'RGBA'（各一位十六进制）或 None

HEX = "0123456789ABCDEF"


def _alpha_table(soft):
    """覆盖率 → 透明度位（None = 不画）。"""
    if soft >= 3:
        steps = ((.125, None), (.375, "4"), (.625, "8"), (.875, "C"))
    elif soft >= 1:
        steps = ((.3, None), (.7, "8"))       # 和 sideUI 图标一样：不到 30% 不画，30%–70% 半透明
    else:
        steps = ((.5, None),)

    def alpha(c):
        for limit, digit in steps:
            if c < limit:
                return digit
        return "F"
    return alpha


def quantise(an, levels=16, gray=False, soft=1):
    """Analysis → rows × cols 的格子，每格是 'RGBA' 四位十六进制字符串，透明的是 None。"""
    levels = max(2, min(16, int(levels)))
    top = levels - 1
    digit = [HEX[round(round(v * top / 255) * 15 / top)] for v in range(256)]
    alpha = _alpha_table(int(soft))
    cells = []
    i = 0
    for _ in range(an.rows):
        row = []
        for _ in range(an.cols):
            a = alpha(an.cover[i])
            if a is None:
                row.append(None)
            elif gray:
                v = digit[min(255, round(.299 * an.red[i] + .587 * an.green[i] + .114 * an.blue[i]))]
                row.append(v * 3 + a)
            else:
                row.append(digit[min(255, round(an.red[i]))] + digit[min(255, round(an.green[i]))]
                           + digit[min(255, round(an.blue[i]))] + a)
            i += 1
        cells.append(row)
    return cells


# ---------------------------------------------------------------- 富文本

def colour_tag(cell, long_tags=False):
    """一格的颜色标签。短写法 <#RGB> / <#RGBA>，长写法 <color=#RRGGBB> / <color=#RRGGBBAA>。None 是全透明。"""
    if cell is None:
        return "<color=#00000000>" if long_tags else "<#0000>"
    if long_tags:
        body = "".join(c * 2 for c in (cell[:3] if cell[3] == "F" else cell))
        return "<color=#" + body + ">"
    return "<#" + (cell[:3] if cell[3] == "F" else cell) + ">"


def encode_general(cells, size=5, lineheight=50, voffset=0, stream=True, long_tags=False):
    """
    通用图片：<size=N%><line-height=N%> 包住，每格一个 █，每行格数相同（居中显示也不会错位），
    透明格是全透明的 █。stream 为真时颜色只在变化处写一次；为假时每段同色都单独闭合（旧的非流式写法）。
    """
    parts = []
    pushed = 0
    if stream:
        cur = False
        for y, row in enumerate(cells):
            if y:
                parts.append("\n")
            for cell in row:
                if cell != cur:
                    parts.append(colour_tag(cell, long_tags))
                    cur = cell
                    pushed += 1
                parts.append(FILL_GENERAL)
        parts.append("</color>" * min(pushed, COLOUR_STACK))
    else:
        for y, row in enumerate(cells):
            if y:
                parts.append("\n")
            x = 0
            while x < len(row):
                end = x
                while end < len(row) and row[end] == row[x]:
                    end += 1
                parts.append(colour_tag(row[x], long_tags) + FILL_GENERAL * (end - x) + "</color>")
                x = end
    head = "<size=%s%%><line-height=%s%%>" % (fine(size), fine(lineheight))
    tail = "</line-height></size>"
    if voffset:
        em = voffset * (size / 100.0) * (lineheight / 100.0)
        head += "<voffset=%.2fem>" % em
        tail = "</voffset>" + tail
    return head + "".join(parts) + tail


class HintLayout:
    """hint图标 在 1080 高画布上的位置。所有长度都是 Hint 像素。"""

    def __init__(self, cols, rows, width=137, anchor="left", x=96, y=590, aspect="16:9"):
        self.cols, self.rows = cols, rows
        ratio = ASPECTS.get(aspect) if isinstance(aspect, str) else float(aspect)
        self.aspect = ratio or ASPECTS["16:9"]
        self.screen_width = self.aspect * CANVAS_HEIGHT
        # 按标签里写出来的精度取整，这样一行里每一步都正好是一格
        self.pixel = max(.01, round(float(width) / cols, 2))
        self.font = self.pixel * PIXEL_OVERLAP / EDGE_RATIO
        self.width = self.pixel * cols
        self.height = self.pixel * rows
        edge = (self.screen_width - DISPLAY_WIDTH) / 2      # 文字区左边离屏幕左边
        if anchor == "center":
            self.screen_left = self.screen_width / 2 + x - self.width / 2
        elif anchor == "right":
            self.screen_left = self.screen_width - x - self.width
        else:
            self.screen_left = float(x)
        self.left = self.screen_left - edge                  # 相对文字区左边
        self.top = float(y)

    def baseline(self, row):
        return self.top + (row + .5) * self.pixel + self.font * CENTER_RATIO

    def voffset(self, row):
        return BASELINE_ZERO - self.baseline(row)


def encode_hint(cells, layout, anchors=True):
    """
    hint图标：整张图 line-height 0，每行自己一个 voffset；mspace 把每个 ■ 的步长固定成一格，
    行首和透明的空档用 <space> 跳过；颜色只在变化处写。anchors 为真时带上首尾两行占位，
    可以直接当一条完整的 Hint 发；为假时只有图标这一段，拼进别的 Hint 里用。
    """
    sb = ["<line-height=0><align=left><size=", fine(layout.font), "><mspace=", fine(layout.pixel), ">"]
    colour = None
    pushed = 0
    pixel = layout.pixel
    for y, row in enumerate(cells):
        started = False
        x = 0.0
        at, n = 0, len(row)
        while at < n:
            cell = row[at]
            end = at
            while end < n and row[end] == cell:
                end += 1
            if cell is not None:
                if not started:
                    sb.append("<voffset=" + fine(layout.voffset(y)) + ">")
                    started = True
                want = layout.left + at * pixel
                if abs(want - x) > .001:
                    sb.append("<space=" + fine(want - x) + ">")
                tag = colour_tag(cell)
                if tag != colour:
                    sb.append(tag)
                    colour = tag
                    pushed += 1
                sb.append(FILL_HINT * (end - at))
                x = layout.left + end * pixel
            at = end
        if started:
            sb.append("\n")
    sb.append("</mspace></size></align></voffset>")
    sb.append("</color>" * min(pushed, COLOUR_STACK))
    body = "".join(sb)
    return ANCHOR_TOP + "\n" + body + ANCHOR_BOTTOM if anchors else body


# ---------------------------------------------------------------- 回读校验

_TOKEN = re.compile(r"<(/?)(#[0-9A-Fa-f]+|[a-zA-Z\-]+)(?:=([^>]*))?>|([█■P])|(\n)")


def _cell_of(value, strict=True):
    """
    标签里的颜色 → 'RGBA' 格子值；全透明返回 None；认不出返回 False。
    本工具写出的颜色每通道只有 16 档（#RRGGBB 里两位相同）；strict 为假时别的颜色就近取一档（读 V1.2 的输出用）。
    """
    h = value.lstrip("#").upper()
    if re.fullmatch(r"[0-9A-F]+", h) is None:
        return False
    if len(h) in (3, 4):
        cell = h if len(h) == 4 else h + "F"
    elif len(h) in (6, 8):
        if any(h[i] != h[i + 1] for i in range(0, len(h), 2)):
            if strict:
                return False
            h = "".join(HEX[round(int(h[i:i + 2], 16) / 17)] * 2 for i in range(0, len(h), 2))
        cell = h[0::2] if len(h) == 8 else h[0::2] + "F"
    else:
        return False
    return None if cell[3] == "0" else cell


def decode_general(text, strict=True):
    """把通用图片的富文本读回成格子。返回 (cells, problems)。"""
    problems = []
    rows, row = [], []
    stack, cur = [], "FFFF"
    for m in _TOKEN.finditer(text):
        close, name, value, char, newline = m.groups()
        if newline:
            rows.append(row)
            row = []
        elif char:
            if char != FILL_GENERAL:
                problems.append("出现了不该有的字符 %s" % char)
            row.append(cur)
        elif name.startswith("#") or name == "color":
            if close:
                cur = stack.pop() if stack else "FFFF"
            else:
                cell = _cell_of(name if name.startswith("#") else value, strict)
                if cell is False:
                    problems.append("认不出的颜色标签 %s" % m.group(0))
                    continue
                if len(stack) < COLOUR_STACK + 1:
                    stack.append(cur)
                cur = cell
    rows.append(row)
    return rows, problems


def decode_hint(text, layout):
    """按 Hint 的排版规则把富文本读回成格子：每个 ■ 落在第几行第几列。返回 (cells, problems)。"""
    problems = []
    cells = [[None] * layout.cols for _ in range(layout.rows)]
    cur = "FFFF"
    x, voffset, mspace, size = 0.0, 0.0, 0.0, 0.0
    for m in _TOKEN.finditer(text):
        close, name, value, char, newline = m.groups()
        if newline:
            x = 0.0
        elif char == "P":
            continue
        elif char:
            if char != FILL_HINT:
                problems.append("出现了不该有的字符 %s" % char)
            col = (x - layout.left) / layout.pixel
            row = (BASELINE_ZERO - voffset - size * CENTER_RATIO - layout.top) / layout.pixel - .5
            ci, ri = round(col), round(row)
            slack = min(.45, max(.02, .02 / layout.pixel))     # 标签里的数只有两位小数
            if abs(col - ci) > slack or abs(row - ri) > slack:
                problems.append("有像素没落在格子上（列 %.2f，行 %.2f）" % (col, row))
            elif not (0 <= ci < layout.cols and 0 <= ri < layout.rows):
                problems.append("有像素画到了图外（列 %d，行 %d）" % (ci, ri))
            elif cells[ri][ci] is not None:
                problems.append("第 %d 行第 %d 列画了两次" % (ri + 1, ci + 1))
            else:
                cells[ri][ci] = cur
            x += mspace
        elif close:
            if name == "voffset":
                voffset = 0.0
            elif name == "mspace":
                mspace = 0.0
        elif name.startswith("#") or name == "color":
            cell = _cell_of(name if name.startswith("#") else value)
            if cell is False or cell is None:
                problems.append("认不出的颜色标签 %s" % m.group(0))
            else:
                cur = cell
        elif name in ("voffset", "space", "mspace", "size"):
            try:
                number = float(value)
            except ValueError:
                problems.append("认不出的数值 %s" % m.group(0))
                continue
            if name == "voffset":
                voffset = number
            elif name == "space":
                x += number
            elif name == "mspace":
                mspace = number
            else:
                size = number
    return cells, problems


def check(text, cells, mode, layout=None):
    """把写出来的富文本读回去，和要画的格子逐格比。返回 (ok, problems)。"""
    if mode == "hint":
        back, problems = decode_hint(text, layout)
    else:
        back, problems = decode_general(text)
        widths = {len(r) for r in back}
        if len(back) != len(cells):
            problems.append("行数 %d，应为 %d" % (len(back), len(cells)))
        if widths != {len(cells[0])}:
            problems.append("有的行不是 %d 格" % len(cells[0]))
    if not problems and back != cells:
        problems.append("回读结果和要画的图不一致")
    problems = list(OrderedDict.fromkeys(problems))[:5]
    return not problems, problems


# ---------------------------------------------------------------- 统计和预览

def measure(text, cells):
    visible = sum(c is not None for row in cells for c in row)
    partial = sum(c is not None and c[3] != "F" for row in cells for c in row)
    total = sum(len(row) for row in cells)
    colours = len({c for row in cells for c in row if c is not None})
    data = text.encode("utf-8")
    return dict(bytes=len(data), chars=len(text), cells=total, visible=visible, transparent=total - visible,
                partial=partial, colours=colours, tags=text.count("<"))


def cells_image(cells):
    """格子 → 每格一个像素的 RGBA 图。"""
    rows, cols = len(cells), len(cells[0])
    data = bytearray(cols * rows * 4)
    i = 0
    for row in cells:
        for c in row:
            if c is not None:
                data[i] = int(c[0], 16) * 17
                data[i + 1] = int(c[1], 16) * 17
                data[i + 2] = int(c[2], 16) * 17
                data[i + 3] = int(c[3], 16) * 17
            i += 4
    return Image.frombytes("RGBA", (cols, rows), bytes(data))


def checkerboard(size, square=8, light=(255, 255, 255), dark=(226, 228, 233)):
    w, h = size
    tile = Image.new("RGB", (square * 2, square * 2), light)
    tile.paste(dark, (0, 0, square, square))
    tile.paste(dark, (square, square, square * 2, square * 2))
    board = Image.new("RGB", size)
    for y in range(0, h, square * 2):
        for x in range(0, w, square * 2):
            board.paste(tile, (x, y))
    return board


def preview_image(cells, cell_aspect=1.0, long_side=640, back="checker"):
    """
    预览图：按真实比例放大（cell_aspect 是一格的宽 ÷ 高），透明处露出棋盘格，半透明按透明度叠上去。
    back 也可以给一个 (r, g, b) 当底色。
    """
    rows, cols = len(cells), len(cells[0])
    w_units, h_units = cols * cell_aspect, float(rows)
    scale = max(1.0, long_side / max(w_units, h_units))
    size = (max(1, round(w_units * scale)), max(1, round(h_units * scale)))
    art = cells_image(cells).resize(size, Image.NEAREST)
    base = checkerboard(size) if back == "checker" else Image.new("RGB", size, tuple(back))
    base.paste(art, (0, 0), art)
    return base


# ---------------------------------------------------------------- 一次完整的转换

class Result:
    __slots__ = ("text", "cells", "cols", "rows", "mode", "layout", "stats", "ok", "problems", "bg_colour")


def convert_image(img, mode="general", analysis=None, **opt):
    """
    转一张已经打开的 RGBA 图。opt 是 GENERAL_DEFAULTS / HINT_DEFAULTS 里的那些键，没给的用默认值。
    analysis 可以传上一次的分析结果（网格和去背景参数都没变时），省掉最慢的一步。
    """
    o = dict(HINT_DEFAULTS if mode == "hint" else GENERAL_DEFAULTS)
    o.update({k: v for k, v in opt.items() if v is not None})
    cols, rows = max(1, int(o["cols"])), max(1, int(o["rows"]))
    if analysis is None:
        analysis = analyse(img, cols, rows, o["bg_mode"], parse_colour(o["bg_color"]), o["bg_tol"], o["bg_inner"])
    cells = quantise(analysis, o["levels"], o["gray"], o["soft"])
    res = Result()
    res.mode, res.cols, res.rows, res.cells = mode, cols, rows, cells
    res.bg_colour = analysis.bg_colour
    if mode == "hint":
        res.layout = HintLayout(cols, rows, o["width"], o["anchor"], o["x"], o["y"], o["aspect"])
        res.text = encode_hint(cells, res.layout, o["anchors"])
    else:
        res.layout = None
        res.text = encode_general(cells, o["size"], o["lineheight"], o["voffset"], o["stream"], o["long_tags"])
    res.stats = measure(res.text, cells)
    res.ok, res.problems = check(res.text, cells, mode, res.layout)
    return res


def analysis_key(o):
    """这些参数不变，分析结果就能重用。"""
    return (int(o["cols"]), int(o["rows"]), o["bg_mode"], str(o["bg_color"]).upper(), int(o["bg_tol"]), bool(o["bg_inner"]))


def level_costs(analysis, mode, o):
    """每一档颜色精度要多少字节：[(档数, 字节数), ...]。"""
    out = []
    layout = HintLayout(analysis.cols, analysis.rows, o["width"], o["anchor"], o["x"], o["y"], o["aspect"]) if mode == "hint" else None
    for levels in LEVEL_CHOICES:
        cells = quantise(analysis, levels, o["gray"], o["soft"])
        if mode == "hint":
            text = encode_hint(cells, layout, o["anchors"])
        else:
            text = encode_general(cells, o["size"], o["lineheight"], o["voffset"], o["stream"], o["long_tags"])
        out.append((levels, len(text.encode("utf-8"))))
    return out


def output_paths(source, outdir, mode):
    """和 V1.2 一样：每张图片一个文件夹。hint 模式的文件名多一个 .hint，两种模式互不覆盖。"""
    source = Path(source)
    base = Path(outdir) if outdir else source.parent / "richtext_out"
    # Windows 的文件夹名不能以空格或点结尾（「流萤 .png」这种名字在 V1.2 里会保存失败）
    name = source.stem.rstrip(" .") or "image"
    folder = base / name
    suffix = ".hint" if mode == "hint" else ""
    return folder, folder / (name + suffix + ".txt"), folder / ("preview_" + name + suffix + ".png")


def csharp_literal(text):
    """富文本 → C# 字符串字面量，贴进插件代码用。"""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def copy_to_clipboard(text):
    """复制到 Windows 剪贴板（Unicode），失败返回 False。"""
    try:
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
        kernel32.GlobalLock.restype = wintypes.LPVOID
        kernel32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
        kernel32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
        user32.OpenClipboard.argtypes = (wintypes.HWND,)
        user32.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HANDLE)
        data = text.encode("utf-16-le") + b"\x00\x00"
        for _ in range(10):                      # 别的程序正占着剪贴板时稍等再试
            if user32.OpenClipboard(None):
                break
            kernel32.Sleep(30)
        else:
            return False
        try:
            user32.EmptyClipboard()
            handle = kernel32.GlobalAlloc(0x0002, len(data))
            if not handle:
                return False
            ptr = kernel32.GlobalLock(handle)
            ctypes.memmove(ptr, data, len(data))
            kernel32.GlobalUnlock(handle)
            return bool(user32.SetClipboardData(13, handle))
        finally:
            user32.CloseClipboard()
    except Exception:
        return False


# ---------------------------------------------------------------- V1.2 的原写法（--legacy，逐字节相同）

def _legacy_convert(path, cols, rows, nobg, bg_th, size, lineheight, voffset, stream=True):
    img = Image.open(path).convert("RGB")
    px = img.resize((cols, rows), Image.BILINEAR).load()
    grid = [[(px[x, y][0] // 16 * 16, px[x, y][1] // 16 * 16, px[x, y][2] // 16 * 16) for x in range(cols)] for y in range(rows)]
    bg = None
    if nobg:
        def dark(c):
            return c[0] < bg_th and c[1] < bg_th and c[2] < bg_th
        bg = [[False] * cols for _ in range(rows)]
        dq = deque()
        seeds = [(x, y) for x in range(cols) for y in (0, rows - 1)] + [(x, y) for y in range(rows) for x in (0, cols - 1)]
        for x, y in seeds:
            if dark(grid[y][x]) and not bg[y][x]:
                bg[y][x] = True
                dq.append((x, y))
        while dq:
            x, y = dq.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < cols and 0 <= ny < rows and not bg[ny][nx] and dark(grid[ny][nx]):
                    bg[ny][nx] = True
                    dq.append((nx, ny))

    def tag(c):
        return "<color=#00000000>" if c is None else "<color=#%02X%02X%02X>" % c

    parts = []
    if stream:
        cur = False
        for y in range(rows):
            for x in range(cols):
                c = None if (bg and bg[y][x]) else grid[y][x]
                if c != cur:
                    parts.append(tag(c))
                    cur = c
                parts.append("█")
            if y < rows - 1:
                parts.append("\n")
        parts.append("</color>")
    else:
        for y in range(rows):
            runs, cur, start = [], False, 0
            for x in range(cols):
                c = None if (bg and bg[y][x]) else grid[y][x]
                if c != cur:
                    if cur is not False:
                        runs.append((cur, x - start))
                    cur, start = c, x
            runs.append((cur, cols - start))
            parts.append("".join(tag(c) + "█" * n + "</color>" for c, n in runs))
            if y < rows - 1:
                parts.append("\n")
    body = "".join(parts)
    head = f"<size={size}%><line-height={lineheight}%>"
    tail = "</line-height></size>"
    if voffset:
        em = voffset * (size / 100) * (lineheight / 100)
        head += f"<voffset={em:.2f}em>"
        tail = "</voffset>" + tail
    return head + body + tail


# ---------------------------------------------------------------- 命令行

def _number(text):
    value = float(text)
    return int(value) if value == int(value) else value


def build_parser():
    ap = argparse.ArgumentParser(description="图片转 TextMeshPro 富文本像素画（富文本转换器 V%s）" % VERSION)
    ap.add_argument("images", nargs="*", help="图片路径")
    ap.add_argument("--dir", help="批量处理文件夹里的所有图片")
    ap.add_argument("--mode", choices=("general", "hint"), default="general", help="general 通用图片（默认）；hint 给 SCP:SL Hint 用的图标")
    ap.add_argument("--cols", type=int, help="网格列数（通用默认 50，hint 默认 96）")
    ap.add_argument("--rows", type=int, help="网格行数（通用默认 50；hint 默认按图片比例）")
    ap.add_argument("--lock-ratio", action="store_true", help="行数按图片长宽比自动算（忽略 --rows）")

    g = ap.add_argument_group("去背景和边缘")
    g.add_argument("--bg", help="off 不去；auto 自动取图片边缘的颜色；或写一个颜色 #RRGGBB")
    g.add_argument("--bg-tol", type=int, help="和背景色每通道相差不超过这个数就算背景，0–255")
    g.add_argument("--bg-inner", action="store_true", help="图里面被围住的同色区域也去掉")
    g.add_argument("--nobg", action="store_true", help="旧写法：去掉和边缘连通的深色背景")
    g.add_argument("--bg-th", type=int, default=64, help="旧写法的深色阈值（默认 64）")
    g.add_argument("--soft", type=int, choices=(0, 1, 3), help="边缘半透明档数：0 关，1 标准（默认），3 细腻")

    g = ap.add_argument_group("颜色")
    g.add_argument("--levels", type=int, help="每通道颜色档数 2–16（默认 16）；档数越少字节越少")
    g.add_argument("--gray", action="store_true", help="转成灰度")

    g = ap.add_argument_group("通用图片")
    g.add_argument("--size", type=_number, help="字号百分比（默认 5）")
    g.add_argument("--lineheight", type=_number, help="行高百分比（默认 50）")
    g.add_argument("--voffset", type=int, help="整体上移多少格（换算成 em，默认 0）")
    g.add_argument("--no-stream", dest="stream", action="store_false", help="每段同色都单独闭合标签（旧的非流式写法）")
    g.add_argument("--long-tags", action="store_true", help="用 <color=#RRGGBB> 长标签，不用 <#RGB>")
    g.add_argument("--legacy", action="store_true", help="完全按 V1.2 的写法输出（逐字节相同）")

    g = ap.add_argument_group("hint图标（1080 高的 Hint 画布）")
    g.add_argument("--width", type=float, help="图标显示宽度，Hint 像素（默认 137）")
    g.add_argument("--anchor", choices=("left", "center", "right"), help="水平基准：屏幕左边 / 中线 / 右边（默认 left）")
    g.add_argument("--x", type=float, help="水平偏移：离基准的距离（中线时是图标中心的偏移）")
    g.add_argument("--y", type=float, help="图标顶边离屏幕顶的距离（默认 590）")
    g.add_argument("--aspect", choices=tuple(ASPECTS), help="屏幕比例，左右基准时用来换算（默认 16:9）")
    g.add_argument("--no-anchors", dest="anchors", action="store_false", help="不带首尾两行占位，只输出图标这一段")
    g.add_argument("--budget", type=int, help="字节预算，超过时提示（默认 65534）")

    g = ap.add_argument_group("输出")
    g.add_argument("--outdir", help="输出文件夹（默认是图片旁边的 richtext_out）")
    g.add_argument("--preview", action="store_true", help="同时生成预览图")
    g.add_argument("--copy", action="store_true", help="只有一张图片时，把结果复制到剪贴板")
    return ap


def options_from_args(args):
    """命令行参数 → convert_image 的选项（没写的留给默认值）。"""
    o = {}
    for key in ("cols", "rows", "soft", "levels", "size", "lineheight", "voffset", "width", "anchor", "x", "y", "aspect", "budget", "bg_tol"):
        value = getattr(args, key)
        if value is not None:
            o[key] = value
    o["stream"], o["anchors"] = args.stream, args.anchors
    o["gray"], o["long_tags"], o["bg_inner"] = args.gray, args.long_tags, args.bg_inner
    if args.bg is not None:
        if args.bg.lower() in ("off", "auto"):
            o["bg_mode"] = args.bg.lower()
        else:
            o["bg_mode"], o["bg_color"] = "color", hex_colour(parse_colour(args.bg))
    elif args.nobg:
        # 旧参数：RGB 都小于阈值的算背景，也就是离黑色每通道不超过 阈值-1
        o["bg_mode"], o["bg_color"] = "color", "#000000"
        o.setdefault("bg_tol", max(0, args.bg_th - 1))
    elif args.mode == "general":
        o["bg_mode"] = "off"
    return o


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    files = [Path(p) for p in args.images]
    if args.dir:
        files += sorted(p for p in Path(args.dir).iterdir() if p.suffix.lower() in EXTS)
    files = [f for f in files if f.exists()]
    if not files:
        sys.exit("没有找到图片文件")

    opt = options_from_args(args)
    defaults = HINT_DEFAULTS if args.mode == "hint" else GENERAL_DEFAULTS
    lock = args.lock_ratio or (args.mode == "hint" and args.rows is None)
    budget = opt.get("budget", HINT_LIMIT)
    print("共 %d 张图片，%s%s" % (len(files), "V1.2 写法" if args.legacy else ("hint图标" if args.mode == "hint" else "通用图片"),
                              "，行数按图片比例" if lock and not args.legacy else ""))
    failed = 0
    for f in files:
        folder, txt_path, png_path = output_paths(f, args.outdir, "general" if args.legacy else args.mode)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if args.legacy:
                cols, rows = opt.get("cols", 50), opt.get("rows", 50)
                text = _legacy_convert(f, cols, rows, args.nobg, args.bg_th, opt.get("size", 5), opt.get("lineheight", 50),
                                       opt.get("voffset", 0), args.stream)
                cells, problems = decode_general(text, strict=False)       # V1.2 的颜色是 8 位的，只核对行列数
                ok = not problems and len(cells) == rows and all(len(r) == cols for r in cells)
                stats = measure(text, cells)
                aspect = 1.0
            else:
                img = open_image(f)
                o = dict(opt)
                cols = o.get("cols", defaults["cols"])
                if lock:
                    o["rows"] = locked_rows(cols, img.size)
                res = convert_image(img, args.mode, **o)
                text, cells, ok, problems, stats = res.text, res.cells, res.ok, res.problems, res.stats
                aspect = 1.0
            txt_path.write_text(text, encoding="utf-8")
        except Exception as e:
            failed += 1
            print("✗ %s 失败: %s" % (f.name, e))
            continue
        over = stats["bytes"] > budget
        note = "色块 %d/%d（%d×%d），%d 色，%d 字节（%d 字符）" % (
            stats["visible"], stats["cells"], len(cells[0]), len(cells), stats["colours"], stats["bytes"], stats["chars"])
        if over:
            note += "，超过 %d 字节" % budget
        if not ok:
            note += "，问题: " + "; ".join(problems)
            failed += 1
        print("%s %s -> %s  [%s]" % ("✓" if ok and not over else "!" if ok else "✗", f.name, txt_path, note))
        if args.preview:
            preview_image(cells, aspect).save(png_path)
            print("  预览: %s" % png_path)
        if args.copy and len(files) == 1:
            print("  已复制到剪贴板" if copy_to_clipboard(text) else "  剪贴板复制失败")
    print("完成" if not failed else "完成，%d 张有问题" % failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
