; Folder Locker - Inno Setup Installer Script
; To compile: Install Inno Setup from https://jrsoftware.org/isinfo.php
; Then right-click this file and select "Compile"

#define MyAppName "Folder Locker"
#define MyAppVersion "1.0"
#define MyAppPublisher "FolderLocker"
#define MyAppURL "https://github.com/folderlocker"
#define MyAppExeName "FolderLocker.exe"

[Setup]
AppId={{8A2C4B1F-3D9E-4A1C-B7E2-5F6D8A9C0B3E}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=installer
OutputBaseFilename=FolderLocker_Setup_v{#MyAppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/c taskkill /f /im {#MyAppExeName} 2>nul"; Flags: runhidden

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  AppDataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    AppDataDir := ExpandConstant('{userappdata}\FolderLocker');
    if DirExists(AppDataDir) then
      if MsgBox('Do you also want to remove all locked folder data?', mbConfirmation, MB_YESNO) = IDYES then
        DelTree(AppDataDir, True, True, True);
  end;
end;
