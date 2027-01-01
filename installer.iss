; Eidos 1.0.0, Windows x64, per-user installation
#ifndef AppVersion
#define AppVersion "1.1.1"
#endif
[Setup]
AppId={{924E83AA-163D-4F9B-B53E-11A4E630BE92}
AppName=Eidos
AppPublisher=Skotchiks
AppPublisherURL=https://www.youtube.com/@Skotchiks
AppSupportURL=https://github.com/PikaChYGG/Eidos/issues
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}.0
DefaultDirName={localappdata}\Programs\Eidos
DefaultGroupName=Eidos
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=release_artifacts
OutputBaseFilename=Eidos-Setup-{#AppVersion}-x64
SetupIconFile=assets\Eidos.ico
UninstallDisplayIcon={app}\Eidos.exe
Compression=lzma2/fast
SolidCompression=no
WizardStyle=modern
LicenseFile=LICENSE
InfoBeforeFile=INSTALL_RU.txt
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; Flags: unchecked

[Files]
Source: "dist\Eidos\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "LICENSE_AUDIT_RU.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "NOTICE"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "INSTALL_RU.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "release_artifacts\Eidos-{#AppVersion}-source.zip"; DestDir: "{app}\source"; Flags: ignoreversion

[Icons]
Name: "{group}\Eidos"; Filename: "{app}\Eidos.exe"; Parameters: "--show"
Name: "{autodesktop}\Eidos"; Filename: "{app}\Eidos.exe"; Parameters: "--show"; Tasks: desktopicon

[Run]
Filename: "{app}\Eidos.exe"; Parameters: "--show"; Description: "Запустить Eidos"; Flags: nowait postinstall skipifsilent
