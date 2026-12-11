#ifndef AppVersion
  #error Specify /DAppVersion from the built Python package
#endif
#ifndef PortableSource
  #error Specify /DPortableSource with the staged portable directory
#endif
#ifndef OutputDirectory
  #error Specify /DOutputDirectory
#endif

[Setup]
AppId={{297090BA-2F00-4999-A1A0-10329069B076}
AppName=YYS MaaPlus
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\YYS MaaPlus
DefaultGroupName=YYS MaaPlus
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDirectory}
OutputBaseFilename=YYS-MaaPlus-{#AppVersion}-Windows-Setup
Compression=lzma2
SolidCompression=yes

[Files]
Source: "{#PortableSource}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\YYS MaaPlus"; Filename: "{app}\python\pythonw.exe"; Parameters: "-m yys tray"; WorkingDir: "{app}"; AppUserModelID: "YYS.MaaPlus"

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-m yys tray"; Description: "Launch YYS MaaPlus"; Flags: nowait postinstall skipifsilent
