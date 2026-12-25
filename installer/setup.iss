#define MyAppName "R3E Boxengasse"
#define MyAppPublisher "Pfoetiman76"
#define MyAppURL "https://github.com/Pfoetiman76/r3e-boxengasse"
#ifndef MyAppVersion
#define MyAppVersion "0.2.0.0"
#endif

[Setup]
AppId={{8E4C2F63-9A17-4D5B-B3E2-7C60F1A2D948}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
DefaultDirName={localappdata}\R3E-Boxengasse
DefaultGroupName=R3E Boxengasse
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist-installer
OutputBaseFilename=R3E-Boxengasse-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=R3E Boxengasse

[Languages]
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\R3E-Boxengasse\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\R3E Boxengasse"; Filename: "{app}\R3E-Boxengasse.exe"
Name: "{group}\{cm:UninstallProgram,R3E Boxengasse}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\R3E Boxengasse"; Filename: "{app}\R3E-Boxengasse.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\R3E-Boxengasse.exe"; Description: "R3E Boxengasse starten"; Flags: nowait postinstall skipifsilent
