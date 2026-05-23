@echo off
cd /d "%~dp0"
python tracker.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Failed to generate dashboard. Check the error above.
    pause
    exit /b 1
)
start "" "dashboard.html"
