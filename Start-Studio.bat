@echo off
setlocal
title NanoPro Reel Maker - Local RTX Studio
rem ------------------------------------------------------------------
rem  NanoPro Reel Maker - Local Studio launcher (Windows)
rem   - runs from this folder (no hardcoded paths)
rem   - updates the repository and checks dependencies
rem   - keeps Classic Studio on http://localhost:8501
rem   - ensures New NanoPro is running on http://localhost:8502
rem ------------------------------------------------------------------
cd /d "%~dp0"

echo ================================================================
echo    NanoPro Reel Maker - Local RTX Studio
echo    Folder: %CD%
echo ================================================================
echo.

set "PY_EXE="
where python >nul 2>nul
if not errorlevel 1 (
  python -c "import sys" >nul 2>nul && set "PY_EXE=python"
)
if not defined PY_EXE (
  where py >nul 2>nul
  if not errorlevel 1 (
    py -c "import sys" >nul 2>nul && set "PY_EXE=py"
  )
)
if not defined PY_EXE (
  if exist "%LOCALAPPDATA%\Python\bin\python.exe" set "PY_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
)
if not defined PY_EXE goto :no_python
echo [i] Using Python: %PY_EXE%

rem --- Pull the latest code from GitHub without prompting -------------
if not exist ".git" goto :dependencies
set "GIT_TERMINAL_PROMPT=0"
echo [i] Checking for updates (git pull)...
git pull --ff-only >nul 2>nul

:dependencies
rem --- Install / update dependencies into this Python -----------------
echo [1/3] Installing / checking dependencies (the first run can take a few minutes)...
"%PY_EXE%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :pip_failed
"%PY_EXE%" -c "import streamlit" >nul 2>nul
if errorlevel 1 goto :pip_failed

rem --- Ensure New NanoPro Universal Studio (:8502) is listening --------
netstat -ano | findstr ":8502" | findstr "LISTENING" >nul
if not errorlevel 1 goto :classic_check
echo [i] Starting New NanoPro (Universal Reel Maker) on http://localhost:8502 ...
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process -FilePath '%PY_EXE%' -ArgumentList '-m','streamlit','run','studio_v24.py','--server.port','8502','--server.headless','true','--server.enableCORS','false' -WorkingDirectory '%CD%' -WindowStyle Hidden -RedirectStandardOutput '%TEMP%\nanopro_studio_8502.log' -RedirectStandardError '%TEMP%\nanopro_studio_8502_err.log'"

:classic_check
rem --- If Classic Studio is already running, open it and finish --------
netstat -ano | findstr ":8501" | findstr "LISTENING" >nul
if errorlevel 1 goto :start_classic
echo [i] A Studio is already running on port 8501.
echo     Opening http://localhost:8501 in your browser ...
start "" http://localhost:8501
timeout /t 3 >nul
exit /b 0

:start_classic
echo [2/3] Starting the Classic Studio server on http://localhost:8501 ...
echo        Keep this window open while you use the Studio. Press Ctrl+C to stop.
echo.
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://localhost:8501'"
"%PY_EXE%" -m streamlit run app.py --server.port 8501 --server.headless true --server.enableCORS false
set "EXITCODE=%errorlevel%"
echo.
echo [3/3] Studio stopped (exit code %EXITCODE%).
echo        If the browser said 'can''t be reached', copy the error above.
echo.
pause
exit /b %EXITCODE%

:no_python
echo.
echo [ERROR] A working Python interpreter was not found.
echo         Install Python 3.10+ and enable 'Add python.exe to PATH'.
echo         Then close this window and run Start-Studio.bat again.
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
