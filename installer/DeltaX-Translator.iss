; Instalador de Windows 11 x64. Incluye Python y todas las bibliotecas: no requiere nada previo.
#ifndef Version
  #define Version "1.1.0"
#endif
[Setup]
AppId={{7B1E6C2A-5C1F-4B7E-9C2D-DE17A0000001}
AppName=DeltaX Translator
AppVersion={#Version}
AppPublisher=DeltaX
DefaultDirName={autopf}\DeltaX Translator
DefaultGroupName=DeltaX Translator
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputDir=..\salida
OutputBaseFilename=DeltaX-Translator-{#Version}-Windows-x64-Instalador
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
UninstallDisplayIcon={app}\DeltaX-Translator.exe

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[InstallDelete]
; Evita mezclar bibliotecas de una copia anterior incompleta.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\reunion\dist\DeltaX-Translator\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\DeltaX Translator"; Filename: "{app}\DeltaX-Translator.exe"
Name: "{autodesktop}\DeltaX Translator"; Filename: "{app}\DeltaX-Translator.exe"; Tasks: escritorio

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"

[Run]
Filename: "{app}\DeltaX-Translator.exe"; Description: "Abrir DeltaX Translator"; Flags: nowait postinstall skipifsilent
