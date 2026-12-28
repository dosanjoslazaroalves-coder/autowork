param([string]$OutputDirectory = "")

$ErrorActionPreference = 'Stop'
$desktopRoot = Split-Path -Parent $PSScriptRoot
$config = Get-Content -Raw -LiteralPath (Join-Path $desktopRoot 'tauri-app\src-tauri\tauri.conf.json') | ConvertFrom-Json
$version = $config.version
$bundleDirectory = Join-Path $desktopRoot 'tauri-app\src-tauri\target\release\bundle\nsis'
$setupFiles = @(Get-ChildItem -LiteralPath $bundleDirectory -Filter "*${version}*.exe" -File)
if ($setupFiles.Count -ne 1) { throw 'Expected exactly one NSIS installer.' }
$releaseDirectory = if ($OutputDirectory) { [IO.Path]::GetFullPath($OutputDirectory) } else { Join-Path $desktopRoot "releases\v$version" }
New-Item -ItemType Directory -Force -Path $releaseDirectory | Out-Null
$releasePath = Join-Path $releaseDirectory "AUTOWORK_v${version}_Setup.exe"
Copy-Item -LiteralPath $setupFiles[0].FullName -Destination $releasePath
$hash = (Get-FileHash -LiteralPath $releasePath -Algorithm SHA256).Hash
"$hash  $([IO.Path]::GetFileName($releasePath))" | Set-Content -LiteralPath (Join-Path $releaseDirectory 'SHA256SUMS.txt') -Encoding ascii
Write-Output $releasePath
Write-Output $hash
