param([string]$OutputDirectory = "")
$ErrorActionPreference = "Stop"

$appRoot = Split-Path -Parent $PSScriptRoot
$defaultCorePath = [IO.Path]::GetFullPath((Join-Path $appRoot ".."))
$corePath = if ($env:AUTOWORK_CORE_PATH) { [IO.Path]::GetFullPath($env:AUTOWORK_CORE_PATH) } else { $defaultCorePath }
if (-not (Test-Path -LiteralPath (Join-Path $corePath "core\servico_api.py"))) {
  throw "Núcleo AUTOWORK não encontrado em '$corePath'. Defina AUTOWORK_CORE_PATH."
}

# Always use the requested interpreter or the core environment. A global
# pyinstaller/python must never silently change which dependencies are bundled.
$python = if ($env:PYTHON_EXECUTABLE) { $env:PYTHON_EXECUTABLE } else { Join-Path $corePath ".venv\Scripts\python.exe" }
if (-not (Test-Path -LiteralPath $python)) {
  throw "Python do núcleo não encontrado em '$python'. Defina PYTHON_EXECUTABLE."
}

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
& $python -c "import PyInstaller, fastapi, uvicorn, speech_recognition, pyaudio, psutil, pyautogui, pywinauto, win32gui, google.genai, dotenv, requests, tzdata, piper, onnxruntime, numpy, sounddevice, pypdf, openpyxl, PIL, defusedxml.ElementTree; print('Dependências do sidecar verificadas.')"
if ($LASTEXITCODE -ne 0) { throw "Dependências incompletas no ambiente '$python'. Instale os requirements do núcleo e PyInstaller nesse ambiente." }

$dataPath = Join-Path $corePath "modules\dados"
if (-not (Test-Path -LiteralPath (Join-Path $dataPath "paises_capitais.json"))) {
  throw "Recursos do núcleo ausentes: $dataPath"
}

$sourcePath = Join-Path $appRoot "python"
$distPath = if ($OutputDirectory) { [IO.Path]::GetFullPath($OutputDirectory) } else { $sourcePath }
$workPath = if ($OutputDirectory) { Join-Path $distPath "work" } else { Join-Path $appRoot ".tmp\autowork-api-build" }
$specPath = if ($OutputDirectory) { Join-Path $distPath "spec" } else { Join-Path $appRoot ".tmp\autowork-api-spec" }
New-Item -ItemType Directory -Force -Path $distPath | Out-Null
$buildArguments = @(
  "-m", "PyInstaller", "--noconfirm", "--onedir", "--console",
  "--name", "autowork-api", "--distpath", $distPath,
  "--workpath", $workPath,
  "--specpath", $specPath,
  "--paths", $corePath,
  "--paths", $sourcePath,
  "--add-data", "$dataPath;modules/dados",
  "--add-data", "$(Join-Path $appRoot 'packaging');packaging",
  "--collect-data", "tzdata",
  "--collect-data", "speech_recognition",
  "--copy-metadata", "fastapi",
  "--copy-metadata", "uvicorn",
  "--hidden-import", "core.servico_api",
  "--hidden-import", "core.orquestrador",
  "--hidden-import", "audio.captura",
  "--hidden-import", "audio.reconhecimento",
  "--hidden-import", "dispatcher",
  "--hidden-import", "interpretador",
  "--hidden-import", "filtro",
  "--hidden-import", "apresent",
  "--hidden-import", "interface.terminal",
  "--collect-submodules", "uvicorn",
  "--collect-submodules", "core",
  "--collect-submodules", "audio",
  "--collect-submodules", "comd_rapidos",
  "--collect-submodules", "persn_emcoes",
  "--collect-submodules", "sistema_toke",
  "--collect-submodules", "sist_comd_complex",
  "--collect-submodules", "modules.tempo",
  "--collect-submodules", "modules.clima",
  "--collect-submodules", "modules.localizacao",
  "--collect-submodules", "conversa",
  "--collect-data", "piper",
  "--collect-binaries", "piper",
  "--hidden-import", "piper.voice",
  "--exclude-module", "piper.train",
  "--exclude-module", "torch",
  "--exclude-module", "tensorflow",
  "--exclude-module", "transformers",
  "--exclude-module", "pytest",
  "--collect-data", "onnxruntime",
  "--collect-binaries", "onnxruntime",
  "--collect-submodules", "providers",
  "--collect-submodules", "google.genai",
  "--copy-metadata", "google-genai",
  "--hidden-import", "dotenv",
  "--collect-submodules", "pywinauto",
  "--collect-submodules", "comtypes",
  "--hidden-import", "win32gui",
  "--hidden-import", "win32api",
  "--hidden-import", "win32process",
  "--hidden-import", "pythoncom",
  "--add-data", "$(Join-Path $corePath 'models\piper');models/piper",
  (Join-Path $sourcePath "api.py")
)
& $python (Join-Path $PSScriptRoot 'collect-licenses.py')
if ($LASTEXITCODE -ne 0) { throw 'Falha ao coletar avisos de dependências.' }
$buildLog = if ($OutputDirectory) { Join-Path $distPath 'sidecar-build.log' } else { Join-Path $appRoot '.tmp\sidecar-v050-build.log' }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $buildLog) | Out-Null
$previousErrorPreference = $ErrorActionPreference
try {
  # Windows PowerShell wraps native stderr (including INFO) as ErrorRecord.
  # The actual build exit code, not the logging stream, decides success.
  $ErrorActionPreference = 'Continue'
  & $python @buildArguments *> $buildLog
  $buildExitCode = $LASTEXITCODE
}
finally { $ErrorActionPreference = $previousErrorPreference }
if ($buildExitCode -ne 0) { Get-Content -LiteralPath $buildLog -Tail 50; throw "Falha ao gerar o sidecar FastAPI/Core com PyInstaller." }
if (-not (Test-Path -LiteralPath (Join-Path $distPath "autowork-api\autowork-api.exe"))) {
  throw "PyInstaller não produziu o sidecar esperado."
}
Write-Host "Sidecar em diretório criado em $(Join-Path $distPath 'autowork-api\autowork-api.exe'). Log: $buildLog"
