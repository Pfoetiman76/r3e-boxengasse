; Inno Setup Skript fuer R3E Boxengasse (PitBoss-Basis + integrierter Setup-Coach)
; Baut aus dist\R3E-Boxengasse\ einen Windows-Installer.
; Version kommt aus der Umgebungsvariable APP_VERSION (in CI aus dem Git-Tag).
#define AppName "R3E Boxengasse"
#ifndef AppVer
  #define AppVer GetEnv("APP_VERSION")
#endif
#if AppVer == ""
  #define AppVer "0.0.0"
#endif

[Setup]
AppName={#AppName}
AppVersion={#AppVer}
AppPublisher=Pfoetiman76
AppPublisherURL=https://github.com/Pfoetiman76/r3e-boxengasse
AppSupportURL=https://github.com/Pfoetiman76/r3e-boxengasse
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
UninstallDisplayName={#AppName} {#AppVer}
OutputDir=Output
OutputBaseFilename=R3E-Boxengasse-Setup-{#AppVer}
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
PrivilegesRequired=lowest
SetupIconFile=..\assets\boxengasse_app_icon.ico
UninstallDisplayIcon={app}\R3E-Boxengasse.exe

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "Desktop-Verknüpfung erstellen"; GroupDescription: "Zusätzliche Symbole:"

[Files]
Source: "..\dist\R3E-Boxengasse\*"; DestDir: "{app}"; Excludes: "piper"; Flags: recursesubdirs createallsubdirs ignoreversion
; Piper-Stimme (VOLL-Installer): PyInstaller 6 legt Datendateien unter _internal ab
Source: "..\dist\R3E-Boxengasse\_internal\piper\*"; DestDir: "{app}\piper"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\R3E-Boxengasse.exe"
Name: "{group}\{#AppName} deinstallieren"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\R3E-Boxengasse.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\R3E-Boxengasse.exe"; Description: "{#AppName} starten"; Flags: nowait postinstall skipifsilent
