#define MyAppName "Photolith Resist Manager"
#define MyAppVersion "1.0.3"
#define MyAppPublisher "Lab"
#define MyAppExeName "PhotolithResistManager.exe"

[Setup]
AppId={{7B70C2B8-73B8-4BD6-8F31-1A89A96FA9D6}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\PhotolithResistManager
DefaultGroupName={#MyAppName}
OutputDir=..\release
OutputBaseFilename=PhotolithResistManager_Setup_v{#MyAppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "autostart"; Description: "Start automatically when Windows starts"; GroupDescription: "Startup options:"; Flags: checkedonce
Name: "firewall"; Description: "Allow access from devices on the same WiFi/LAN through Windows Firewall"; GroupDescription: "Network options:"; Flags: checkedonce

[Files]
Source: "..\dist\PhotolithResistManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Open Photolith Resist Manager"; Filename: "http://127.0.0.1:5000/home"
Name: "{group}\Start Server"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"

[Registry]
Root: HKLM; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "PhotolithResistManager"; ValueData: """{app}\{#MyAppExeName}"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{cmd}"; Parameters: "/C taskkill /IM {#MyAppExeName} /F /T"; Flags: runhidden waituntilterminated; StatusMsg: "Stopping old server process..."; Check: IsUpgrade
Filename: "{cmd}"; Parameters: "/C netsh advfirewall firewall delete rule name=""Photolith Resist Manager"""; Flags: runhidden waituntilterminated; Tasks: firewall
Filename: "{cmd}"; Parameters: "/C netsh advfirewall firewall add rule name=""Photolith Resist Manager"" dir=in action=allow program=""{app}\{#MyAppExeName}"" enable=yes profile=private"; Flags: runhidden waituntilterminated; Tasks: firewall; StatusMsg: "Adding Windows Firewall rule..."
Filename: "{app}\{#MyAppExeName}"; Description: "Start {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM {#MyAppExeName} /F /T"; Flags: runhidden waituntilterminated; RunOnceId: "StopPhotolithResistManager"
Filename: "{cmd}"; Parameters: "/C netsh advfirewall firewall delete rule name=""Photolith Resist Manager"""; Flags: runhidden waituntilterminated; RunOnceId: "DeletePhotolithResistManagerFirewallRule"

[Code]
function IsUpgrade(): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\{#MyAppExeName}'));
end;
