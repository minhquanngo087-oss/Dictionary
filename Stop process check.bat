@echo off
echo Stopping the AI Linguist background process...
echo.

REM Check if pythonw.exe is running
tasklist /FI "IMAGENAME eq pythonw.exe" /NH | find /I "pythonw.exe" >nul
if errorlevel 1 (
    echo No AI Linguist process found running.
    echo.
    pause
    exit
)

REM Kill pythonw.exe without /T flag
taskkill /F /IM pythonw.exe
if errorlevel 1 (
    echo Failed to stop the process. Please close manually.
    echo.
    pause
    exit
)

echo Successfully stopped the AI Linguist process.
echo.
timeout /T 2 /NOBREAK >nul
exit