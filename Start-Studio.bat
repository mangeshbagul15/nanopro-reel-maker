@echo off
setlocal
title NanoPro Reel Maker - Local RTX Studio
rem ------------------------------------------------------------------
rem  NanoPro Reel Maker - Local Studio launcher (Windows)
rem   - runs from this folder (no hardcoded paths)
rem   - installs / updates the Python dependencies automatically
rem   - starts the Studio on http://localhost:8501
rem   - opens the browser only AFTER the server is actually ready
rem   - keeps this window open on error so the message is readable
rem ------------------------------------------------------------------
cd /d "%~dp0"

echo ================================================================
echo    NanoPro Reel Maker - Local RTX Studio
echo    Folder: %CD%
echo ================================================================
echo.

rem --- 1) Verify a real Python interpreter is available --------------
where python >nul 2>nul
if errorlevel 1 goto :no_python
python -c "import sys" >nul 2>nul
if errorlevel 1 goto :no_python

rem --- 2) Pull the latest code from GitHub (never prompts) -----------
if exist ".git" (
    set "GIT_TERMINAL_PROMPT=0"
    echo [i] Checking for updates (git pull)...
    git pull --ff-only >nul 2>nul
)

rem --- 3) Install / update dependencies into THIS Python -------------
echo [1/3] Installing / checking dependencies (the first run can take a few minutes)...
python -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :pip_failed

python -c "import streamlit" >nul 2>nul
if errorlevel 1 goto :pip_failed

rem --- Ensure New NanoPro Universal Studio (:8502) is also listening ---
set "HAS_8502=0"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8502" ^| findstr "LISTENING"') do set "HAS_8502=1"
if "%HAS_8502%"=="0" (
    echo [i] Starting New NanoPro ^(Universal Reel Maker^) on http://localhost:8502 ...
    powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process -FilePath 'python' -ArgumentList '-m','streamlit','run','app_new.py','--server.port','8502','--server.headless','true','--server.enableCORS','false' -WorkingDirectory '%CD%' -WindowStyle Hidden -RedirectStandardOutput '%TEMP%\nanopro_studio_8502.log' -RedirectStandardError '%TEMP%\nanopro_studio_8502_err.log'"
)

rem --- 3) If Classic Studio is already running, just open the browser -----
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8501" ^| findstr "LISTENING"') do (
    echo [i] A Studio is already running on port 8501 (PID %%p).
    echo     Opening http://localhost:8501 in your browser ...
    start "" http://localhost:8501
    timeout /t 3 >nul
    exit /b 0
)

echo [2/3] Starting the Studio server on http://localhost:8501 ...
echo        Keep this window open while you use the Studio. Press Ctrl+C to stop.
echo.

rem --- 4) Open the browser once the server answers (max ~60s) --------
start "" powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 60;$i++){try{(Invoke-WebRequest -UseBasicParsing 'http://localhost:8501' -TimeoutSec 1)|Out-Null;Start-Process 'http://localhost:8501';break}catch{Start-Sleep -Seconds 1}}"

rem --- 5) Run Streamlit (blocks until you press Ctrl+C) --------------
python -m streamlit run app.py --server.port 8501 --server.headless true --server.enableCORS false

set EXITCODE=%errorlevel%
echo.
echo [3/3] Studio stopped (exit code %EXITCODE%).
echo        If the browser said "can't be reached", copy the error above.
echo.
pause
exit /b %EXITCODE%

:no_python
echo.
echo [ERROR] A working Python interpreter was not found.
echo         1. Install Python 3.10+ from https://www.python.org/downloads/
echo         2. During setup tick "Add python.exe to PATH".
echo         3. Close this window, then double-click Start-Studio.bat again.
echo.
pause
exit /b 1

:pip_failed
echo.
echo [ERROR] Could not install the required Python packages.
echo         Check your internet connection and the messages above, then retry.
echo.
pause
exit /b 1
