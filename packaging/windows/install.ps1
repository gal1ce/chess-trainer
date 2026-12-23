# Puts Lossless into your user folder and the start menu. No administrator needed. Run it again to update.
#   install.ps1            install or update, then start
#   install.ps1 -Remove    take the app away; your games and settings stay
#   -Move: the package was only unpacked for this, on the same disk.  NO_START=1 only installs
param([switch]$Remove, [switch]$Move)
$ErrorActionPreference = 'Stop'
$base = Join-Path $env:LOCALAPPDATA 'Lossless'; $app = Join-Path $base 'program'
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'Lossless.lnk'
$entry = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Lossless'

function Stop-Ours {      # only our own: what runs from the program folder, the engine too
  $mine = { Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith("$app\", [StringComparison]::OrdinalIgnoreCase) } }
  & $mine | Stop-Process -Force -ErrorAction SilentlyContinue
  for ($i = 0; $i -lt 50 -and (& $mine); $i++) { Start-Sleep -Milliseconds 200 }
}
function Drop($path) {      # a virus scanner may still hold a file for a moment
  for ($i = 0; Test-Path -LiteralPath $path; $i++) {
    try { Remove-Item -LiteralPath $path -Recurse -Force } catch { if ($i -ge 20) { throw }; Start-Sleep -Milliseconds 500 }
  }
}

Set-Location $env:TEMP      # not in a folder that goes away
if ($Remove) {
  Stop-Ours; Drop $app
  Remove-Item -LiteralPath $menu, $entry -Recurse -Force -ErrorAction SilentlyContinue
  "Lossless is removed. Your games and settings are still in $base\data"
  exit 0
}

$here = $PSScriptRoot
if ($here -eq $app) { throw 'This is the installed copy. Run install.ps1 from the folder you unpacked.' }
& "$here\python\python.exe" -c 'pass'
if ($LASTEXITCODE) { throw 'This package does not run on this computer. It needs 64-bit Windows 10 or newer.' }
'Installing Lossless...'
New-Item -ItemType Directory -Force "$base\data" | Out-Null
Drop "$app.new"
if ($Move) { Move-Item -LiteralPath $here "$app.new" } else { Copy-Item -LiteralPath $here "$app.new" -Recurse }
Stop-Ours; Drop $app
for ($i = 0; ; $i++) { try { Move-Item -LiteralPath "$app.new" $app; break } catch { if ($i -ge 20) { throw }; Start-Sleep -Milliseconds 500 } }

$run = "-X utf8 -s `"$app\start.pyw`""
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($menu)
$s.TargetPath = "$app\python\pythonw.exe"; $s.Arguments = $run; $s.WorkingDirectory = $app
$s.IconLocation = "$app\icon.ico"; $s.Description = 'Learn from your own chess games'
$s.Save()
New-Item -Force $entry | Out-Null
$values = @{ DisplayName = 'Lossless'; DisplayVersion = (Get-Content "$app\app\version.txt").Trim(); Publisher = 'gal1ce'; DisplayIcon = "$app\icon.ico"
  InstallLocation = $app; UninstallString = "powershell -NoProfile -ExecutionPolicy Bypass -File `"$app\install.ps1`" -Remove" }
foreach ($k in $values.Keys) { Set-ItemProperty $entry $k $values[$k] }
foreach ($k in 'NoModify', 'NoRepair') { Set-ItemProperty $entry $k 1 -Type DWord }
'Done. Lossless is in your start menu now.'
if ($env:NO_START -ne '1') { 'Opening it...'; Start-Process "$app\python\pythonw.exe" $run -WorkingDirectory $app }
