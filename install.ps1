# Installs Lossless on Windows: the program and an entry in the start menu. No administrator needed.
#   irm https://raw.githubusercontent.com/gal1ce/lossless/main/install.ps1 | iex
# NO_START=1 only installs. Remove it again in Settings, Apps.
& {
  $ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
  $file = 'lossless-windows-x86_64.tar.gz'
  $from = if ($env:LOSSLESS_FROM) { $env:LOSSLESS_FROM } else { 'https://github.com/gal1ce/lossless/releases/latest/download' }
  $work = Join-Path $env:LOCALAPPDATA 'Lossless\update'
  if (Test-Path $work) { Remove-Item $work -Recurse -Force }
  New-Item -ItemType Directory -Force $work | Out-Null
  'Downloading Lossless...'
  & curl.exe -fL --progress-bar -o "$work\package.tar.gz" "$from/$file"
  if ($LASTEXITCODE) { throw 'The download failed. Try again.' }
  & curl.exe -fsSL -o "$work\latest.json" "$from/latest.json"
  if ($LASTEXITCODE) { throw 'The download failed. Try again.' }
  $asset = (Get-Content "$work\latest.json" -Raw -Encoding UTF8 | ConvertFrom-Json).assets | Where-Object name -eq $file
  if ("sha256:$((Get-FileHash "$work\package.tar.gz").Hash)" -ne $asset.digest) { throw 'The download is not the file the release names. Run this again.' }
  & "$env:SystemRoot\System32\tar.exe" -xzf "$work\package.tar.gz" -C $work
  if ($LASTEXITCODE) { throw 'The package could not be unpacked.' }
  & powershell -NoProfile -ExecutionPolicy Bypass -File "$work\lossless\install.ps1" -Move
  if ($LASTEXITCODE) { throw 'Lossless could not be installed.' }
}
