@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
set "PY=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PY=%~dp0.venv\Scripts\python.exe"
if "%~1"=="" (
    "%PY%" -B -X utf8 "%~dp0detect.py" --help
) else (
    "%PY%" -B -X utf8 "%~dp0detect.py" %*
)
set "status=%errorlevel%"
if not defined SCI_V12_BATCH pause
exit /b %status%
