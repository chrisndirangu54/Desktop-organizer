@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo Python Launcher was not found.
    echo Install Python 3.10 or newer from https://www.python.org/downloads/windows/
    echo Ensure the Python Launcher and Tcl/Tk are included.
    pause
    exit /b 1
)

py -3 -c "import sys, tkinter; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 (
    echo Python 3.10 or newer with Tkinter is required.
    echo Re-run the Python installer and ensure Tcl/Tk support is installed.
    pause
    exit /b 1
)

py -3 "%~dp0tandao_file_agent.py" %*
set "APP_EXIT=%ERRORLEVEL%"
if not "%APP_EXIT%"=="0" (
    echo.
    echo Tandao File Intelligence exited with code %APP_EXIT%.
    pause
)
exit /b %APP_EXIT%
