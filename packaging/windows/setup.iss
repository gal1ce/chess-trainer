; One file to double-click. It unpacks the package and hands over to its own install.ps1, so there is one way to install.
;   iscc /DVersion=0.2.0 /DSource=<unpacked package> /O<folder> setup.iss
[Setup]
AppName=Lossless
AppVersion={#Version}
AppPublisher=gal1ce
AppPublisherURL=https://github.com/gal1ce/lossless
DefaultDirName={localappdata}\Lossless
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0.17763
CreateAppDir=no
Uninstallable=no
DisableReadyPage=no
OutputBaseFilename=Lossless-Setup
SetupIconFile={#Source}\icon.ico
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes

[Messages]
ReadyLabel1=Lossless will be installed for you, without administrator rights.
ReadyLabel2b=It opens in your browser when it is ready. Your games and settings stay on this computer.
FinishedLabelNoIcons=Lossless is in your start menu and opens in your browser now.

[Files]
Source: "{#Source}\*"; DestDir: "{tmp}\lossless"; Flags: recursesubdirs createallsubdirs

[Code]
procedure CurStepChanged(Step: TSetupStep);
var code: Integer;
begin
  if Step <> ssPostInstall then exit;
  WizardForm.StatusLabel.Caption := 'Putting it in place...';
  if not Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{tmp}\lossless\install.ps1') + '" -Move', '', SW_HIDE, ewWaitUntilTerminated, code) or (code <> 0) then
    RaiseException('Lossless could not be put in place (' + IntToStr(code) + ').');
end;
