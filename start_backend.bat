@echo off
setlocal
title Driver Drowsiness Backend

echo.
echo ================================================
echo   Driver Drowsiness Detection - Backend Launcher
echo ================================================
echo.
echo Starting FastAPI with auto-reload...

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_backend.ps1"
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [ERROR] Backend did not start successfully. Exit code: %EXIT_CODE%
    pause
)

endlocal
