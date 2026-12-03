#define MyAppName "AwaveSQ"
#define MyAppVersion "0.9.2-alpha"
#define MyAppPublisher "AwaveSQ"
#define MyAppExeName "AwaveSQ.exe"

[Setup]
SetupIconFile=..\assets\AwaveSQ.ico
; Keep this AppId unchanged across all releases to preserve upgrade detection.
AppId={{A7A9B2E8-1A51-4A3E-8A51-0D5F1C0B0505}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\AwaveSQ
DefaultGroupName=AwaveSQ
UsePreviousAppDir=yes
UsePreviousGroup=yes
UsePreviousTasks=yes
PrivilegesRequired=lowest
Uninstallable=yes
CloseApplications=yes
RestartApplications=no
OutputDir=Output
OutputBaseFilename=AwaveSQ-Setup-0.9.2-alpha
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительные значки:"; Flags: unchecked

[Files]
Source: "..\dist\AwaveSQ\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\docs\USER_MANUAL_RU.md"; DestDir: "{app}\docs"; DestName: "Руководство пользователя AwaveSQ.md"; Flags: ignoreversion

[Icons]
Name: "{group}\AwaveSQ"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Руководство пользователя AwaveSQ"; Filename: "{app}\docs\Руководство пользователя AwaveSQ.md"
Name: "{autodesktop}\AwaveSQ"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{autodesktop}\Руководство пользователя AwaveSQ"; Filename: "{app}\docs\Руководство пользователя AwaveSQ.md"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить AwaveSQ"; Flags: postinstall nowait skipifsilent
