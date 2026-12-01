$ErrorActionPreference = 'Continue'
$core = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'autowork\AUTOWORK'
$app = Join-Path $core 'APP_AUTOWORK'
$python = Join-Path $core '.venv\Scripts\python.exe'
$node = Join-Path ${env:ProgramFiles} 'nodejs\node.exe'
$pnpm = Join-Path $core '.tools\pnpm\node_modules\.bin\pnpm.cmd'
Write-Host "Núcleo: $core"
foreach ($arquivo in @((Join-Path $core 'core\servico_api.py'), (Join-Path $app 'package.json'), $python, $node, $pnpm, (Join-Path $app 'node_modules\electron\dist\electron.exe'))) {
    Write-Host "$(if (Test-Path -LiteralPath $arquivo -PathType Leaf) {'OK'} else {'AUSENTE'}) $arquivo"
}
if (Test-Path -LiteralPath $node) { $env:PATH = (Split-Path -Parent $node) + [IO.Path]::PathSeparator + $env:PATH; & $node --version }
if (Test-Path -LiteralPath $pnpm) { & $pnpm --version }
if (Test-Path -LiteralPath $python) { & $python --version; & $python -m pip check }
foreach ($url in @('http://127.0.0.1:47100/health','http://127.0.0.1:11434/api/tags')) {
    try { $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3; Write-Host "$url HTTP $($r.StatusCode)" } catch { Write-Host "$url indisponível" }
}
Write-Host 'Diagnóstico concluído; nenhum pacote foi instalado.'
