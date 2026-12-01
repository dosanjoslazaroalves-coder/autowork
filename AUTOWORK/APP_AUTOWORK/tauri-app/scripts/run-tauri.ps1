param(
  [ValidateSet("dev", "build")]
  [string]$Mode = "dev",
  [switch]$BuildSidecar,
  [switch]$SkipSidecar
)

$ErrorActionPreference = "Stop"
$appRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$desktopRoot = (Resolve-Path (Join-Path $appRoot "..")).Path
$tauriRoot = Join-Path $appRoot "src-tauri"

$cargo = Get-Command cargo -ErrorAction SilentlyContinue
if (-not $cargo -and (Test-Path -LiteralPath (Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe'))) {
  $env:PATH = "$(Join-Path $env:USERPROFILE '.cargo\bin');$env:PATH"
  $cargo = Get-Command cargo
}
if (-not $cargo) {
  throw "Rust/Cargo não está instalado. Instale o toolchain Rust antes de iniciar o Tauri."
}

$nativeCli = [bool](Get-Command cargo-tauri -ErrorAction SilentlyContinue)
$localPnpm = Join-Path $desktopRoot "..\.tools\pnpm\node_modules\pnpm\bin\pnpm.cjs"
if (-not $nativeCli -and -not (Get-Command pnpm -ErrorAction SilentlyContinue) -and -not (Test-Path -LiteralPath $localPnpm)) {
  throw "Tauri CLI ausente. Instale cargo tauri ou disponibilize pnpm para usar o CLI oficial."
}

if (($Mode -eq "build" -or $BuildSidecar) -and -not $SkipSidecar) {
  $buildScript = Join-Path $desktopRoot "scripts\build-sidecar.ps1"
  & powershell -NoProfile -ExecutionPolicy Bypass -File $buildScript
  if ($LASTEXITCODE -ne 0) { throw "A compilação do sidecar Python falhou." }
}

Push-Location $appRoot
try {
  if ($nativeCli) { & cargo tauri $Mode }
  elseif (Test-Path -LiteralPath $localPnpm) { & node $localPnpm dlx '@tauri-apps/cli@2.13.0' $Mode }
  else { & pnpm dlx '@tauri-apps/cli@2.13.0' $Mode }
  if ($LASTEXITCODE -ne 0) { throw "O comando Tauri terminou com código $LASTEXITCODE." }
}
finally { Pop-Location }
