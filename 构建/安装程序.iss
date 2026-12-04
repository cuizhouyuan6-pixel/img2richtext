; 富文本转换器安装包。用 Inno Setup 6 编译：ISCC.exe 安装程序.iss
; 先运行 打包.ps1 生成「点击启动转换器.exe」。产物在 构建\发布\。
#define AppName "富文本转换器"
#define AppVer "2.0.1"
#define AppExe "点击启动转换器.exe"

[Setup]
AppId={{6B0C1C55-0E0B-4C7C-9E38-2D5B6E0F7A21}
AppName={#AppName}
AppVersion={#AppVer}
AppVerName={#AppName} V{#AppVer}
AppPublisher=cuizhouyuan6-pixel
AppPublisherURL=https://github.com/cuizhouyuan6-pixel/img2richtext
VersionInfoVersion=2.0.1.0
DefaultDirName={localappdata}\Programs\img2richtext
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; 参数文件写在程序旁边，所以装在当前用户自己的目录里，不要管理员权限。
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
SetupIconFile=app.ico
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=发布
OutputBaseFilename=img2richtext-v{#AppVer}-Setup
Compression=lzma2
SolidCompression=yes
CloseApplications=yes

[Languages]
Name: "chinesesimp"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"

[Files]
Source: "..\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\使用说明.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\第三方组件许可.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\卸载{#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "打开{#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 只删程序自己写的参数文件；「输出」文件夹里是用户转换的结果，保留。
Type: files; Name: "{app}\img2richtext_config.json"
