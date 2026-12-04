# 富文本转换器

把图片转成 TextMeshPro 富文本像素画的 Windows 小工具：每个像素一个方块字符，颜色写在标签里。可以用在任何 TextMeshPro 文本，也可以直接生成 SCP: Secret Laboratory 的 Hint 图标。

转换不联网，图片不会上传。

![通用图片模式](截图/通用图片.png)

## 下载

到 [Releases](https://github.com/cuizhouyuan6-pixel/img2richtext/releases/latest) 下载最新版：

| 文件 | 用法 |
|---|---|
| `img2richtext-v2.0.1-Setup.exe` | 安装包。双击安装，带开始菜单快捷方式和卸载程序，不需要管理员权限 |
| `img2richtext-v2.0.1-portable.zip` | 免安装版。解压后双击 `点击启动转换器.exe` |

需要 64 位 Windows 10 或 11。程序没有代码签名，第一次打开时 Windows 可能弹出「Windows 已保护你的电脑」，点「更多信息」→「仍要运行」。

界面用系统自带的 WebView2 显示；窗口打不开时会自动改用浏览器显示同一个界面。

## 两种模式

| | 通用图片 | hint图标 |
|---|---|---|
| 用在哪 | 任何 TextMeshPro 文本 | SCP:SL 的 Hint |
| 排版 | 按字号和行高排，每格一个 `█` | 每行单独定位，每格一个 `■` |
| 透明处 | 全透明的 `█`，居中时不错位 | 用 `<space>` 跳过，不占字节 |
| 大小和位置 | 字号、行高、整体上移多少格 | 显示宽度、水平基准、离屏幕顶多少像素，可以在「屏幕位置」页直接拖动 |

![hint图标模式](截图/hint图标.png)

## 功能

- 拖进窗口或批量添加图片，一次全部转换。
- 去背景：自动取边缘颜色，或用吸管指定颜色。
- 边缘柔和、颜色档数、灰度都可以调，界面实时显示字节数；SCP:SL 单条 Hint 上限 65534 字节，超了会变红。
- 一键复制富文本或 C# 字符串，也可以保存成文件。
- 界面缩放 50%–200%，窗口变窄时自动换布局。
- 带命令行，可以写进自己的脚本。

详细说明见 [使用说明.md](使用说明.md)，各版本的变化见 [CHANGELOG.md](CHANGELOG.md)。

## 命令行

需要 Python 3.10 以上和 Pillow：

```
pip install Pillow
python img2richtext.py 图片.png --mode hint --cols 96 --width 150 --bg auto
python img2richtext.py --help
```

## 从源码运行

```
pip install Pillow pywebview
python img2richtext_gui.py
```

重新打包：先运行 `构建/打包.ps1` 生成程序，再用 [Inno Setup 6](https://jrsoftware.org/isinfo.php) 编译 `构建/安装程序.iss` 生成安装包。

## 许可证

本项目用 [MIT 许可证](LICENSE)：可以自由使用、修改和再发布，保留版权声明即可。

## 第三方组件

发布的程序里带有 Python、Pillow、pywebview 等开源组件，许可原文见 [第三方组件许可.txt](第三方组件许可.txt)。
