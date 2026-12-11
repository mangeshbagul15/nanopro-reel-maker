@echo off
setlocal
rem ------------------------------------------------------------------
rem  NanoPro Reel Maker - background Studio server (Windows)
rem   - starts the Studio silently (no browser, no visible window)
rem   - logs to %TEMP%\nanopro_studio.log
rem ------------------------------------------------------------------
cd /d "%~dp0"

set "LOG=%TEMP%\nanopro_studio.log"
set "LOG_NEW=%TEMP%\nanopro_studio_8502.log"

netstat -ano | findstr ":8501" | findstr "LISTENING" >nul
if errorlevel 1 goto :check_8502
netstat -ano | findstr ":8502" | findstr "LISTENING" >nul
if not errorlevel 1 exit /b 0

:check_8502
where python >nul 2>nul
if errorlevel 1 goto :python_missing

set "GIT_TERMINAL_PROMPT=0"
if not exist ".git" goto :dependencies
 echo [%date% %time%] Pulling latest code... >> "%LOG%"
git pull --ff-only >> "%LOG%" 2>&1

:dependencies
python -c "import streamlit" >nul 2>nul
if not errorlevel 1 goto :ensure_new
 echo [%date% %time%] Installing dependencies... >> "%LOG%"
python -m pip install --disable-pip-version-check -r requirements.txt >> "%LOG%" 2>&1

:ensure_new
netstat -ano | findstr ":8502" | findstr "LISTENING" >nul
if not errorlevel 1 goto :ensure_classic
echo [%date% %time%] Starting New NanoPro on http://localhost:8502 ... >> "%LOG_NEW%"
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process -FilePath 'python' -ArgumentList '-m','streamlit','run','app_new.py','--server.port','8502','--server.headless','true','--server.enableCORS','false' -WorkingDirectory '%CD%' -WindowStyle Hidden -RedirectStandardOutput '%LOG_NEW%' -RedirectStandardError '%TEMP%\nanopro_studio_8502_err.log'"

:ensure_classic
netstat -ano | findstr ":8501" | findstr "LISTENING" >nul
if not errorlevel 1 exit /b 0

echo [%date% %time%] Starting Classic Studio on http://localhost:8501 ... >> "%LOG%"
:run_loop
python -m streamlit run app.py --server.port 8501 --server.headless true --server.enableCORS false >> "%LOG%" 2>&1
netstat -ano | findstr ":8501" | findstr "LISTENING" >nul
if not errorlevel 1 exit /b 0
echo [%date% %time%] Studio exited; restarting in 5s... >> "%LOG%"
timeout /t 5 /nobreak >nul
goto :run_loop

:python_missing
echo [%date% %time%] ERROR: Python not found on PATH. >> "%LOG%"
exit /b 1
