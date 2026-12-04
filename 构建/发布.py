# -*- coding: utf-8 -*-
"""
生成免安装版 zip：python 构建/发布.py（产物在 构建/发布/）
只装程序、源码、界面、说明和打包脚本；配置文件、素材、输出、备份和对比都不带。
已有同名 zip 时不覆盖，先自己改名或删掉。
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import img2richtext  # noqa: E402

PACKAGE = "2.0.1"      # 发布包版本；只改说明或许可证时可以比程序版本新
NAME = "富文本转换器V%s" % img2richtext.VERSION
FILES = ["点击启动转换器.exe", "使用说明.md", "LICENSE", "第三方组件许可.txt", "img2richtext.py", "img2richtext_gui.py",
         "ui/index.html", "ui/styles.css", "ui/app.js",
         "构建/打包.ps1", "构建/发布.py", "构建/安装程序.iss", "构建/requirements.txt", "构建/app.ico", "构建/app.png"]


def main():
    target = ROOT / "构建" / "发布" / ("img2richtext-v%s-portable.zip" % PACKAGE)
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        sys.exit("已经有 %s 了，没有覆盖。" % target.name)
    missing = [f for f in FILES if not (ROOT / f).is_file()]
    if missing:
        sys.exit("缺文件：" + "、".join(missing))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in FILES:
            z.write(ROOT / f, NAME + "/" + f)
    print("%s  %d 个文件  %.1f MB" % (target.name, len(FILES), target.stat().st_size / 1048576))


if __name__ == "__main__":
    main()
