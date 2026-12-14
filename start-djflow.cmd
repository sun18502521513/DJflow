@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
py -3 -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto plain
py -3 -m venv .venv
if errorlevel 1 goto fail
goto deps
:plain
python -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto fail
:deps
".venv\Scripts\python.exe" -c "import streamlit" >nul 2>&1
if not errorlevel 1 goto serve
".venv\Scripts\python.exe" -m pip install streamlit
if errorlevel 1 goto fail
:serve
set "STREAMLIT_BROWSER_GATHER_USAGE_STATS=false"
echo Open http://127.0.0.1:8501 after the server starts. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m streamlit run web.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
if errorlevel 1 goto fail
exit /b 0
:missing
echo Python 3.10+ is required. Install Python for Windows, then run this file again.
:fail
pause
exit /b 1
