; ============================================================
;  MediaEye 安全浏览器（舆情采集工作台）安装包脚本
;  构建：ISCC.exe build_installer.iss
;  依赖：主程序 MediaEyeBrowser.exe + panel/ + tools/MouseDash(打包版) + WebView2 引导器
; ============================================================
#define AppName "安全浏览器"
#define AppFullName "MediaEye 安全浏览器（舆情采集工作台）"
#define AppVersion "1.1.0"
#define AppPublisher "MediaEye"
#define AppExe "MediaEyeBrowser.exe"

[Setup]
AppId={{8F3C1A2E-5B47-4C9D-9E21-6A0D7B4F5C38}
AppName={#AppFullName}
AppVersion={#AppVersion}
AppVerName={#AppFullName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\MediaEyeBrowser
DefaultGroupName=MediaEye 安全浏览器
DisableProgramGroupPage=yes
; 按用户安装（安装目录可写：数据库/日志/WebView2 数据都在程序目录）
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=out
OutputBaseFilename=MediaEyeBrowser-Setup-{#AppVersion}
SetupIconFile=..\app.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppFullName}
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppFullName} 安装程序
; 关掉"可选任务"里的多余项，保持向导简洁
AllowNoIcons=yes

[Languages]
Name: "cn"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
Source: "stage\MediaEyeBrowser.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "stage\panel\*"; DestDir: "{app}\panel"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "stage\app.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "stage\WebView2Loader.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "stage\docs\*.md"; DestDir: "{app}\docs"; Flags: ignoreversion

; 鼠标大师（AI 键鼠小助手）：PyInstaller 打包版，无需 Python 环境
Source: "stage\tools\MouseDash\MouseDash.exe"; DestDir: "{app}\tools\MouseDash"; Flags: ignoreversion
Source: "stage\tools\MouseDash\_internal\*"; DestDir: "{app}\tools\MouseDash\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "stage\tools\MouseDash\docs\*"; DestDir: "{app}\tools\MouseDash\docs"; Flags: ignoreversion recursesubdirs skipifsourcedoesntexist
Source: "stage\tools\MouseDash\config\config.json"; DestDir: "{app}\tools\MouseDash\config"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "stage\tools\MouseDash\macros\*.json"; DestDir: "{app}\tools\MouseDash\macros"; Flags: onlyifdoesntexist
Source: "stage\tools\MouseDash\README.md"; DestDir: "{app}\tools\MouseDash"; Flags: ignoreversion skipifsourcedoesntexist
; ---- 本地离线翻译服务（MiniMT，含内置 en->zh 模型）----
Source: "stage\tools\MiniMT\MiniMT.exe"; DestDir: "{app}\tools\MiniMT"; Flags: ignoreversion
Source: "stage\tools\MiniMT\*.py"; DestDir: "{app}\tools\MiniMT"; Flags: ignoreversion skipifsourcedoesntexist
Source: "stage\tools\MiniMT\README.md"; DestDir: "{app}\tools\MiniMT"; Flags: ignoreversion skipifsourcedoesntexist
Source: "stage\tools\MiniMT\models\*"; DestDir: "{app}\tools\MiniMT\models"; Flags: ignoreversion recursesubdirs createallsubdirs

; 默认配置：仅在不存在时写入（升级不覆盖用户配置，不覆盖数据库）
Source: "stage\mediaeye.ini"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
; WebView2 离线引导器（运行时若缺运行库则静默安装）
Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{app}\_redist"; Flags: ignoreversion uninsneveruninstall

[Icons]
Name: "{group}\{#AppFullName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; IconFilename: "{app}\app.ico"; Tasks: desktopicon

[Run]
; WebView2 运行库（Win10/11 部分机器未预装 → 静默安装；已安装则跳过）
Filename: "{app}\_redist\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; \
  StatusMsg: "正在后台安装 WebView2 运行库（约 1 分钟，装好即可正常使用）…"; \
  Check: not IsWebView2Installed(); Flags: nowait runhidden
Filename: "{app}\{#AppExe}"; Description: "立即启动 {#AppFullName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 卸载时清掉运行期缓存与日志（保留 mediaeye.db 采集数据与 mediaeye.ini 配置，避免误删数据）
Type: filesandordirs; Name: "{app}\webview2-data"
Type: files; Name: "{app}\mobile_debug.log"
Type: files; Name: "{app}\*.log"

[Code]
const
  WebView2Key = 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8B2B-00F4A9A7B0BB}';
  WebView2KeyCU = 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8B2B-00F4A9A7B0BB}';

function HasWebView2At(RootKey: Integer; SubKey: String): Boolean;
var pv: String;
begin
  Result := False;
  if RegQueryStringValue(RootKey, SubKey, 'pv', pv) then
    Result := (pv <> '') and (pv <> '0.0.0.0');
end;

// 文件系统兜底：部分机器的 WebView2 随 Edge/系统更新安装，注册表里没有 F3017226 客户端键
function HasWebView2Under(Base: String): Boolean;
var
  FindRec: TFindRec;
begin
  Result := False;
  if FindFirst(Base + '\*', FindRec) then
  begin
    repeat
      if ((FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0) and
         FileExists(Base + '\' + FindRec.Name + '\msedgewebview2.exe') then
      begin
        Result := True;
        break;
      end;
    until not FindNext(FindRec);
    FindClose(FindRec);
  end;
end;

function IsWebView2Installed(): Boolean;
begin
  Result := HasWebView2At(HKLM, WebView2Key) or
            HasWebView2At(HKLM64, WebView2Key) or
            HasWebView2At(HKCU, WebView2KeyCU) or
            HasWebView2Under(ExpandConstant('{pf32}\Microsoft\EdgeWebView\Application')) or
            HasWebView2Under(ExpandConstant('{pf64}\Microsoft\EdgeWebView\Application')) or
            HasWebView2Under(ExpandConstant('{localappdata}\Microsoft\EdgeWebView\Application'));
  if Result then Log('WebView2 运行库已存在，跳过引导器安装');
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if not IsWebView2Installed() then
      Log('WebView2 runtime missing → 将尝试静默安装引导器');
  end;
end;
