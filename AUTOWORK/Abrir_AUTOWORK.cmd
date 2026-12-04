@echo off
setlocal
set "AUTOWORK_CONFIG_FILE=%~dp0.env"
set "AUTOWORK_STATE_DIR=%LOCALAPPDATA%\AUTOWORK"
if not exist "%~dp0APP_AUTOWORK\.tmp\versao-052\autowork-desktop.exe" (
  echo Executavel local nao encontrado. Use o instalador AUTOWORK 0.5.2.
  pause
  exit /b 1
)
start "" "%~dp0APP_AUTOWORK\.tmp\versao-052\autowork-desktop.exe"
