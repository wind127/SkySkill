@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if errorlevel 1 exit /b 1
set "PYTHONUTF8=1"
set "PLAYWRIGHT_SKIP_BROWSER_GC=1"
if exist "runtime\uv.exe" goto starter
set "PY=.venv\Scripts\python.exe"

if exist "%PY%" (
    "%PY%" -I -c "from skyskill.cli import _prepare; import playwright, pywinauto, tkinter" >nul 2>&1
    if not errorlevel 1 goto launch
)

set "PY=.venv-skyskill\Scripts\python.exe"
if exist "%PY%" (
    "%PY%" -I -c "from skyskill.cli import _prepare; import playwright, pywinauto, tkinter" >nul 2>&1
    if not errorlevel 1 goto launch
)
echo SkySkill ^| Preparing a private Python environment in this folder...
where uv.exe >nul 2>nul
if errorlevel 1 goto python
set "UV_PROJECT_ENVIRONMENT=.venv-skyskill"
uv.exe sync --locked --python 3.12 --all-extras --no-dev --inexact --group build --no-build-isolation-package skyskill
if errorlevel 1 goto failed
goto launch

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
goto launch

:starter
cd /d "%~dp0runtime"
if errorlevel 1 goto failed
set "PY=env\Scripts\python.exe"
set "UV_NO_CONFIG=1"
set "UV_NO_MODIFY_PATH=1"
set "UV_PYTHON_INSTALL_DIR=%CD%\python"
if exist "%PY%" (
    "%PY%" -I -c "from skyskill.cli import _prepare; import playwright, pywinauto, mcp, tkinter" >nul 2>&1
    if not errorlevel 1 goto launch
    goto dependencies
)
echo SkySkill ^| Preparing private Python 3.12. First use needs internet.
".\uv.exe" venv --no-project --managed-python --python 3.12 env
if errorlevel 1 goto failed
:dependencies
echo SkySkill ^| Installing verified packages...
".\uv.exe" pip install --preview-features pylock --python "%PY%" --only-binary :all: --no-index --require-hashes -r pylock.toml
if errorlevel 1 goto failed

:launch
if /i "%~1"=="--local-ai" goto ai
"%PY%" -I -m skyskill start %*
if errorlevel 1 goto failed
exit /b 0

:ai
if not exist "tools\local_ai.py" (
    echo Use the source download for optional local AI. See INSTALL.md.
    exit /b 1
)
"%PY%" -I -m skyskill doctor >nul
if errorlevel 1 (
    "%PY%" -I -m skyskill start --check
    if errorlevel 1 goto failed
)
echo SkySkill ^| Keep this window open. Press Ctrl+C to stop Studio and the local model.
"%PY%" -I tools\local_ai.py
if errorlevel 1 goto failed
exit /b 0

:missing
echo Download SkySkill-Windows-x64.zip from https://github.com/wind127/SkySkill/releases/latest
echo Alternatively install Python 3.10 or later with Tk, or uv from https://docs.astral.sh/uv/
:failed
echo Setup failed. Check the messages above and INSTALL.md. 1>&2
if "%~1"=="" pause
exit /b 1
