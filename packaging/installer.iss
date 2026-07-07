; Instalador de ScribeMeets (Inno Setup).
; Empaqueta la salida onedir de PyInstaller (dist\ScribeMeets\) generada por
; packaging\scribemeets.spec. Requiere correr PyInstaller ANTES (genera tambien
; packaging\icon.ico, usado por SetupIconFile mas abajo). Compilar con:
;   pyinstaller packaging\scribemeets.spec && iscc packaging\installer.iss
; Version override desde CI: iscc /DMyAppVersion=1.2.3 packaging\installer.iss

#ifndef MyAppVersion
#define MyAppVersion "0.1.0"
#endif

#define MyAppName "ScribeMeets"
#define MyAppPublisher "hypersticion"
#define MyAppExeName "ScribeMeets.exe"
#define MyAppId "{{7EE1E19A-CFE3-483D-A3F3-9C153CA69FA1}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
; Instalacion por usuario (sin admin) para minimizar friccion en equipos corporativos.
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\installer_dist
OutputBaseFilename=ScribeMeetsSetup
Compression=lzma2/max
SolidCompression=yes
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#MyAppExeName}
; icon.ico lo genera packaging\scribemeets.spec (a partir de icon.png) en el
; paso previo de PyInstaller del pipeline de build.
SetupIconFile=icon.ico

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Files]
Source: "..\dist\ScribeMeets\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Ejecutar {#MyAppName} ahora"; Flags: nowait postinstall skipifsilent
