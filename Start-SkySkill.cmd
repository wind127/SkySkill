@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PLAYWRIGHT_SKIP_BROWSER_GC=1"
set "PY=.venv\Scripts\python.exe"

if exist "%PY%" (
    "%PY%" -I -c "import skyskill, playwright, pywinauto, tkinter" >nul 2>&1
    if not errorlevel 1 goto browser
)

set "PY=.venv-skyskill\Scripts\python.exe"
if exist "%PY%" (
    "%PY%" -I -c "import skyskill, playwright, pywinauto, tkinter" >nul 2>&1
    if not errorlevel 1 goto browser
)
echo SkySkill ^| Preparing a private Python environment in this folder...
where uv.exe >nul 2>nul
if errorlevel 1 goto python
set "UV_PROJECT_ENVIRONMENT=.venv-skyskill"
uv.exe sync --locked --python 3.12 --all-extras --no-dev --inexact
if errorlevel 1 goto failed
goto browser

:python
if exist "%PY%" goto install
where py.exe >nul 2>nul
if errorlevel 1 goto plain
py.exe -3 -m venv .venv-skyskill
if errorlevel 1 goto failed
goto install

:plain
where python.exe >nul 2>nul
if errorlevel 1 goto missing
python.exe -m venv .venv-skyskill
if errorlevel 1 goto failed

:install
"%PY%" -I -m pip install -e ".[windows,mcp]"
if errorlevel 1 goto failed

:browser
echo SkySkill ^| Checking Chromium...
"%PY%" -I -m skyskill doctor >nul
if not errorlevel 1 goto launch
"%PY%" -I -m playwright install chromium
if errorlevel 1 goto failed
"%PY%" -I -m skyskill doctor
if errorlevel 1 goto failed

:launch
if /i "%~1"=="--local-ai" goto ai
if /i "%~1"=="--check" (
    "%PY%" -I -m skyskill doctor
    exit /b
)
echo SkySkill ^| Keep this window open. Press Ctrl+C to stop.
"%PY%" -I -m skyskill studio %*
if errorlevel 1 goto failed
exit /b 0

:ai
echo SkySkill ^| Keep this window open. Press Ctrl+C to stop Studio and the local model.
"%PY%" -I tools\local_ai.py
if errorlevel 1 goto failed
exit /b 0

:missing
echo Install Python 3.10 or later with Tk, or install uv from https://docs.astral.sh/uv/
:failed
echo Setup failed. Check the messages above and the installation guide in README.md.
if /i not "%~1"=="--check" pause
exit /b 1
