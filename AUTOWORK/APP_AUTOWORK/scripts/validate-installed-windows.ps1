$ErrorActionPreference = 'Stop'
$inputDir = Join-Path $env:RUNNER_TEMP 'autowork-input'
$evidence = Join-Path $env:RUNNER_TEMP 'autowork-validation'
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
$env:AUTOWORK_VALIDATION_DIR = $evidence
$appData = Join-Path $env:APPDATA 'com.autowork.desktop'
$manifest = Get-Content -Raw -LiteralPath (Join-Path $inputDir 'BUILD_INFO.json') | ConvertFrom-Json
$installer = Join-Path $inputDir "AUTOWORK_v$($manifest.version)_Setup.exe"
$setupName = [IO.Path]::GetFileName($installer)
$os = Get-CimInstance Win32_OperatingSystem
$identity = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
$checks = [ordered]@{
  windows = $os.Caption
  build = $os.BuildNumber
  architecture = [Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
  elevated = $identity.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
  sourceRun = $manifest.run_id
  installerCommit = $manifest.commit
  installerName = $setupName
  installerSha256 = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash
  installationMode = 'NSIS silent, current user'
}

function Get-AutoworkRegistration {
  Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -eq 'AUTOWORK' }
}

function Wait-ForCondition([scriptblock]$Test, [string]$Description, [int]$Seconds = 50) {
  $deadline = (Get-Date).AddSeconds($Seconds)
  do {
    if (& $Test) { return }
    Start-Sleep -Milliseconds 300
  } while ((Get-Date) -lt $deadline)
  throw "Timeout: $Description"
}

function Run-Nsis([string]$File) {
  $process = Start-Process -FilePath $File -ArgumentList '/S' -WindowStyle Hidden -PassThru
  if (-not $process.WaitForExit(180000)) {
    Stop-Process -Id $process.Id
    throw "NSIS process timed out: $([IO.Path]::GetFileName($File))"
  }
  if ($process.ExitCode -ne 0) { throw "NSIS exited with code $($process.ExitCode)." }
  return $process.ExitCode
}

$startedInstall = $false
$failure = $null
try {
  if ($checks.architecture -ne 'X64') { throw "Unexpected architecture: $($checks.architecture)" }
  if ($checks.elevated) { throw 'The test must run at regular desktop user privilege.' }
  if ($manifest.run_id -ne '52315119084' -or $manifest.commit -ne 'df91c472077059094d4276c93618c716fc373b8a') {
    throw 'Unexpected build provenance.'
  }
  $expected = (Get-Content -Raw -LiteralPath (Join-Path $inputDir 'SHA256SUMS.txt')).Trim()
  if ($expected -ne "$($checks.installerSha256)  $setupName") { throw 'The installer checksum does not match.' }
  if ((Get-AutoworkRegistration) -or (Test-Path -LiteralPath $appData)) { throw 'The runner was not clean.' }
  $checks.cleanProfile = $true

  $startedInstall = $true
  $checks.installExitCode = Run-Nsis $installer
  Wait-ForCondition { @(Get-AutoworkRegistration).Count -eq 1 } 'current-user installation registration'
  $registration = Get-AutoworkRegistration
  if ($registration.DisplayVersion -ne $manifest.version) { throw 'Installed version differs from the manifest.' }
  if ($registration.UninstallString -notmatch '^\s*"?([^"]*?\\uninstall\.exe)"?(?:\s|$)') { throw 'Uninstaller path missing.' }
  $uninstall = $Matches[1]
  $install = Split-Path -Parent $uninstall
  $exe = Join-Path $install 'autowork-desktop.exe'
  $sidecar = Join-Path $install 'autowork\autowork-api.exe'
  if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'Installed desktop executable missing.' }
  if (-not (Test-Path -LiteralPath $sidecar -PathType Leaf)) { throw 'Bundled core missing.' }
  $menu = [Environment]::GetFolderPath('Programs')
  $shortcuts = @(Get-ChildItem -LiteralPath $menu -Filter 'AUTOWORK.lnk' -Recurse -File)
  $shell = New-Object -ComObject WScript.Shell
  $shortcut = $shortcuts | Where-Object { $shell.CreateShortcut($_.FullName).TargetPath -eq $exe } | Select-Object -First 1
  if (-not $shortcut) { throw 'Start menu shortcut to the installed desktop missing.' }
  $checks.versionRegistered = $registration.DisplayVersion
  $checks.startMenuShortcut = $true
  $checks.bundledSidecar = $true

  $env:AUTOWORK_INSTALLED_EXE = $exe
  $env:AUTOWORK_INSTALLED_SIDECAR = $sidecar
  node (Join-Path $PSScriptRoot 'validate-installed-windows.cjs')
  if ($LASTEXITCODE -ne 0) { throw "Desktop evidence test exited with code $LASTEXITCODE." }
  $checks.desktop = 'passed'
}
catch {
  $failure = $_.Exception.Message
  $checks.error = $failure
}
finally {
  if ($startedInstall) {
    try {
      if (-not $uninstall -and (Get-AutoworkRegistration).UninstallString -match '^\s*"?([^"]*?\\uninstall\.exe)"?(?:\s|$)') {
        $uninstall = $Matches[1]
      }
      if (-not $uninstall -or -not (Test-Path -LiteralPath $uninstall -PathType Leaf)) { throw 'Installed uninstaller missing.' }
      $checks.uninstallExitCode = Run-Nsis $uninstall
      Wait-ForCondition { -not (Get-AutoworkRegistration) -and (-not $exe -or -not (Test-Path -LiteralPath $exe)) } 'uninstallation and registry cleanup'
      if ($shortcut -and (Test-Path -LiteralPath $shortcut.FullName)) { throw 'The Start menu shortcut remained after uninstall.' }
      if ($sidecar -and (Test-Path -LiteralPath $sidecar)) { throw 'The bundled sidecar remained after uninstall.' }
      $checks.uninstalled = $true
      $checks.userDataRetained = Test-Path -LiteralPath $appData
    }
    catch {
      $checks.uninstallError = $_.Exception.Message
      $failure = $failure ?? $checks.uninstallError
    }
  }
  $json = $checks | ConvertTo-Json -Depth 6
  $json | Set-Content -LiteralPath (Join-Path $evidence 'installation.json') -Encoding utf8
  Write-Output $json
}
if ($failure) { throw $failure }
