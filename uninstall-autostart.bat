@echo off
setlocal
title NanoPro Reel Maker - Disable auto-start

set "SHORTCUT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\NanoPro Studio.lnk"

if exist "%SHORTCUT%" (
  del "%SHORTCUT%"
  echo [OK] Startup shortcut removed.
) else (
  echo [i] Startup shortcut was not present.
)
schtasks /delete /tn "NanoProStudioServer" /f >nul 2>nul
if %errorlevel%==0 (
  echo [OK] Scheduled Task NanoProStudioServer removed.
)
echo.
echo     Note: a Studio that is running right now keeps running.
echo     Close it from Task Manager if needed (python / streamlit on port 8501).
echo.
pause
