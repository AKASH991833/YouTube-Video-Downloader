; Inno Setup script. Build: iscc /DAppVersion=0.1.0 installer\setup.iss
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#define AppName "YouTube Video Downloader Pro"
#define AppExe "YouTube-Video-Downloader-Pro.exe"

[Setup]
AppId={{6F1D0C52-9A41-4C0B-8E55-2B0A7C7E1A10}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=AKASH991833
AppPublisherURL=https://github.com/AKASH991833/YouTube-Video-Downloader
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputBaseFilename=YouTube-Video-Downloader-Pro-Setup
OutputDir=Output
SetupIconFile=..\assets\logos\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; per-user by default (no admin needed); the user may choose "all users" in the dialog
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
; same AppId => installing a newer version upgrades in place and keeps user data (stored in %LOCALAPPDATA%)

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\YouTube-Video-Downloader-Pro\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; user data is kept unless the user says yes below

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    if MsgBox('Also delete your settings, history and logs?' + #13#10 + 'Your downloaded media files are never deleted.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{localappdata}\YouTubeVideoDownloaderPro'), True, True, True);
end;
