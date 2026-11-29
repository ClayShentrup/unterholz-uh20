; Inno Setup script for the Windows installer (built by CI)
#define AppVer GetEnv("UH20_VERSION")
[Setup]
AppName=Unterholz UH-20
AppVersion={#AppVer}
AppPublisher=Unterholz
AppPublisherURL=https://github.com/ClayShentrup/unterholz-uh20
DefaultDirName={autopf}\Unterholz UH-20
DefaultGroupName=Unterholz UH-20
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=Unterholz-UH-20-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayName=Unterholz UH-20

[Files]
Source: "..\build\UnterholzUH20_artefacts\Release\VST3\Unterholz UH-20.vst3\*"; DestDir: "{commoncf64}\VST3\Unterholz UH-20.vst3"; Flags: recursesubdirs ignoreversion
Source: "..\build\UnterholzUH20_artefacts\Release\CLAP\Unterholz UH-20.clap"; DestDir: "{commoncf64}\CLAP"; Flags: ignoreversion
Source: "..\build\UnterholzUH20_artefacts\Release\Standalone\Unterholz UH-20.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Unterholz UH-20"; Filename: "{app}\Unterholz UH-20.exe"
