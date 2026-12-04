# 富文本转换器：重新打包成「点击启动转换器.exe」。
# 用法：在资源管理器里右键本文件「使用 PowerShell 运行」，或者在本目录执行：
#   powershell -ExecutionPolicy Bypass -File .\打包.ps1
# 需要本机装有 Python 3.10 以上。打包用的虚拟环境和中间文件都放在系统临时目录，不会弄乱这个文件夹。
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $env:TEMP 'img2richtext-build'
$venv = Join-Path $work 'venv'
$py = Join-Path $venv 'Scripts\python.exe'

if (-not (Test-Path $py)) {
    Write-Host '第一次打包：创建虚拟环境并安装依赖（需要联网）…'
    New-Item -ItemType Directory -Force $work | Out-Null
    python -m venv $venv
    & $py -m pip install --quiet --disable-pip-version-check -r (Join-Path $PSScriptRoot 'requirements.txt')
}

$dist = Join-Path $work 'dist'
Remove-Item -Recurse -Force $dist, (Join-Path $work 'build') -ErrorAction SilentlyContinue
Push-Location $root
try {
    $ErrorActionPreference = 'Continue'      # PyInstaller 把进度写在错误输出里，不能当成出错
    & $py -m PyInstaller --noconfirm --clean --onefile --windowed --log-level WARN `
        --name img2richtext_gui `
        --icon (Join-Path $PSScriptRoot 'app.ico') `
        --add-data ((Join-Path $root 'ui') + ';ui') `
        --exclude-module tkinter --exclude-module _tkinter --exclude-module numpy `
        --distpath $dist --workpath (Join-Path $work 'build') --specpath $work `
        img2richtext_gui.py
    $ErrorActionPreference = 'Stop'
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller 打包失败' }
} finally { Pop-Location }

$exe = Join-Path $root '点击启动转换器.exe'
Copy-Item (Join-Path $dist 'img2richtext_gui.exe') $exe -Force
$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "完成：$exe（$size MB）"
