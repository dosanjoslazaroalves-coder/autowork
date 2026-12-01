param([switch]$Verificar)
$ErrorActionPreference = 'Stop'
$documentos = [Environment]::GetFolderPath('MyDocuments')
$core = Join-Path $documentos 'autowork\AUTOWORK'
$app = Join-Path $core 'APP_AUTOWORK'
$python = Join-Path $core '.venv\Scripts\python.exe'
$pnpm = Join-Path $core '.tools\pnpm\node_modules\.bin\pnpm.cmd'
$node = Join-Path ${env:ProgramFiles} 'nodejs\node.exe'
foreach ($arquivo in @((Join-Path $core 'core\servico_api.py'), (Join-Path $app 'package.json'), $python, $pnpm, $node, (Join-Path $app 'node_modules\electron\dist\electron.exe'))) {
    if (-not (Test-Path -LiteralPath $arquivo -PathType Leaf)) { throw "Dependência ausente: $arquivo. Execute diagnostico_autowork.ps1." }
}
$env:PATH = (Split-Path -Parent $node) + [IO.Path]::PathSeparator + $env:PATH
$env:AUTOWORK_CORE_PATH = $core
$env:PYTHON_EXECUTABLE = $python
& $node --version
& $pnpm --version
& $python -c 'import fastapi, uvicorn, requests, speech_recognition; print("Dependencias essenciais do Python: OK")'
if ($LASTEXITCODE -ne 0) { throw 'Dependências essenciais do Python indisponíveis.' }
if ($Verificar) { Write-Host 'Verificações essenciais concluídas; interface não iniciada.'; return }
Push-Location $app
try {
    & $pnpm start
    if ($LASTEXITCODE -ne 0) { throw "A interface terminou com código $LASTEXITCODE." }
} finally { Pop-Location }
