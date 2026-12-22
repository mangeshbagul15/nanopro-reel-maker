@echo off
title NanoPro Reel Maker 8502 Watchdog
cd /d D:\Nanopro_Reel_Maker_New
if not exist logs mkdir logs
set "LOGFILE=D:\Nanopro_Reel_Maker_New\logs\studio_8502.log"

:loop
echo [%date% %time%] Checking port 8502... >> "%LOGFILE%"
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8502 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if %errorlevel% equ 0 (
    timeout /t 15 /nobreak > nul
    goto loop
)

echo [%date% %time%] Starting Streamlit studio_v24.py on :8502 >> "%LOGFILE%"
py -m streamlit run studio_v24.py --server.port 8502 --server.headless true --server.enableCORS false >> "%LOGFILE%" 2>&1
echo [%date% %time%] Streamlit exited with code %errorlevel% - restarting in 5s >> "%LOGFILE%"
timeout /t 5 /nobreak > nul
goto loop
