; Inno Setup script - builds SmartEye_Setup.exe (a normal Windows installer with a Desktop shortcut).
; Build it from the project folder AFTER dist\SmartEye exists:   iscc installer\SmartEye.iss
#define AppName "Smart Eye Fatigue"
#define AppVersion "1.0.0"

[Setup]
AppId={{6F1B2C84-5E0A-4C6B-9A41-3D7E58A1C9B2}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Smart Eye Fatigue GP2
DefaultDirName={localappdata}\Programs\SmartEyeFatigue
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
OutputDir=..\dist_installer
OutputBaseFilename=SmartEye_Setup
SetupIconFile=..\assets\logo.ico
UninstallDisplayIcon={app}\SmartEye.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: checkedonce
Name: "startup"; Description: "Start Smart Eye with Windows (keeps monitoring in the background)"; GroupDescription: "Background:"; Flags: unchecked

[Files]
Source: "..\dist\SmartEye\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\SmartEye.exe"; Tasks: desktopicon
Name: "{group}\{#AppName}"; Filename: "{app}\SmartEye.exe"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "SmartEyeFatigue"; ValueData: """{app}\SmartEye.exe"" --background"; Tasks: startup; Flags: uninsdeletevalue

[Run]
Filename: "{app}\SmartEye.exe"; Description: "Open Smart Eye Fatigue"; Flags: nowait postinstall skipifsilent
