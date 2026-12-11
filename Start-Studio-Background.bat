@echo off
setlocal
rem ------------------------------------------------------------------
rem  NanoPro Reel Maker - background Studio server (used by auto-start)
rem   - starts the Studio silently (no browser, no visible window)
rem   - used by Start-Studio-Background.vbs / the Windows login shortcut
rem   - logs to %TEMP%\nanopro_studio.log for troubleshooting
rem ------------------------------------------------------------------
cd /d "%~dp0"

set "LOG=%TEMP%\nanopro_studio.log"
set "LOG_NEW=%TEMP%\nanopro_studio_8502.log"

set "HAS_8501=0"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8501" ^| findstr "LISTENING"') do set "HAS_8501=1"
set "HAS_8502=0"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8502" ^| findstr "LISTENING"') do set "HAS_8502=1"

if "%HAS_8501%"=="1" if "%HAS_8502%"=="1" (
    echo [%date% %time%] Both Studios already running on 8501 and 8502. >> "%LOG%"
    exit /b 0
)

where python >nul 2>nul
if errorlevel 1 (
    echo [%date% %time%] ERROR: Python not found on PATH. >> "%LOG%"
    exit /b 1
)

rem --- Pull the latest code from GitHub (never prompts, never hangs) -
set "GIT_TERMINAL_PROMPT=0"
if exist ".git" (
    echo [%date% %time%] Pulling latest code... >> "%LOG%"
    git pull --ff-only >> "%LOG%" 2>&1
)

rem --- Install dependencies only when streamlit is missing -----------
python -c "import streamlit" >nul 2>nul
if errorlevel 1 (
    echo [%date% %time%] Installing dependencies... >> "%LOG%"
    python -m pip install --disable-pip-version-check -r requirements.txt >> "%LOG%" 2>&1
)

if "%HAS_8502%"=="0" (
    echo [%date% %time%] Starting New NanoPro on http://localhost:8502 ... >> "%LOG_NEW%"
    powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process -FilePath 'python' -ArgumentList '-m','streamlit','run','app_new.py','--server.port','8502','--server.headless','true','--server.enableCORS','false' -WorkingDirectory '%CD%' -WindowStyle Hidden -RedirectStandardOutput '%LOG_NEW%' -RedirectStandardError '%TEMP%\nanopro_studio_8502_err.log'"
)

if "%HAS_8501%"=="1" (
    echo [%date% %time%] Classic Studio already running on port 8501; New NanoPro ensured on 8502. >> "%LOG%"
    exit /b 0
)

echo [%date% %time%] Starting Studio on http://localhost:8501 ... >> "%LOG%"
:run_loop
set "HAS_8502=0"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8502" ^| findstr "LISTENING"') do set "HAS_8502=1"
if "%HAS_8502%"=="0" (
    powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process -FilePath 'python' -ArgumentList '-m','streamlit','run','app_new.py','--server.port','8502','--server.headless','true','--server.enableCORS','false' -WorkingDirectory '%CD%' -WindowStyle Hidden -RedirectStandardOutput '%LOG_NEW%' -RedirectStandardError '%TEMP%\nanopro_studio_8502_err.log'"
)
python -m streamlit run app.py --server.port 8501 --server.headless true --server.enableCORS false >> "%LOG%" 2>&1
echo [%date% %time%] Studio exited unexpectedly; restarting in 5s... >> "%LOG%"
timeout /t 5 /nobreak >nul
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8501" ^| findstr "LISTENING"') do exit /b 0
goto :run_loop
