# try.ps1 <folder with the package> <Lossless-Setup.exe>: both ways to install, start, ask, update over the running one, remove
param($Got, $Setup)
$ErrorActionPreference = 'Stop'; $env:NO_BROWSER = '1'
$base = "$env:LOCALAPPDATA\Lossless"; $run = "$base\data\running"
$here = (Resolve-Path "$PSScriptRoot\..\..").Path; $Got = (Resolve-Path $Got).Path; $Setup = (Resolve-Path $Setup).Path
function Ask($more) {
  & "$base\program\python\python.exe" "$here\packaging\try.py" $run @more
  if ($LASTEXITCODE) { Get-Content "$base\data\log.txt"; throw 'It did not answer as it should.' }
}
function First { (Get-Content $run).Split(' ')[0] }

'--- Setup.exe'
$p = Start-Process $Setup '/VERYSILENT /SUPPRESSMSGBOXES /LOG=setup.log' -PassThru; $null = $p.Handle      # -Wait would also wait for the app that it opens
if (-not $p.WaitForExit(300000)) { Get-Content setup.log -Tail 40; throw 'Setup.exe did not finish.' }
if ($p.ExitCode) { Get-Content setup.log -Tail 40; throw "Setup.exe: $($p.ExitCode)" }
Ask @('analyse'); $a = First

'--- the line for PowerShell, over the running one'
$f = "$Got\lossless-windows-x86_64.tar.gz"
@{ assets = @(@{ name = 'lossless-windows-x86_64.tar.gz'; digest = 'sha256:' + (Get-FileHash $f).Hash.ToLower() }) } | ConvertTo-Json -Depth 4 | Set-Content "$Got\latest.json" -Encoding ASCII
$env:LOSSLESS_FROM = 'file:///' + $Got.Replace('\', '/')
Get-Content "$here\install.ps1" -Raw | Invoke-Expression
Start-Sleep 3; Ask @(); if ((First) -eq $a) { throw 'The old one still runs.' }

'--- from the start menu while it runs: only the browser'
$b = First
Start-Process "$([Environment]::GetFolderPath('Programs'))\Lossless.lnk"; Start-Sleep 5
if ((First) -ne $b) { throw 'A second one was started.' }
if (Get-Process | Where-Object { $_.Path -like "$base\*" -and $_.MainWindowHandle -ne 0 }) { throw 'A window is open.' }

'--- remove'
$u = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Lossless').UninstallString
cmd /c $u; if ($LASTEXITCODE) { throw 'remove' }
if ((Test-Path "$base\program") -or -not (Test-Path "$base\data\trainer.db")) { throw 'Not removed as it should be.' }
'ok'
