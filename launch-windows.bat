@echo off
setlocal
chcp 65001 >nul
set "SCRIPT_DIR=%~dp0"
set "PYTHONPATH=%SCRIPT_DIR%src;%PYTHONPATH%"

REM When double-clicked with no CLI arguments, launch windowless pure-Python OLED GUI (no console, no Chrome/Edge)
if "%~1"=="" (
    where pyw >nul 2>nul
    if %errorlevel%==0 (
        start "" pyw -3 -m spacebuds_z
        exit /b 0
    )
    where pythonw >nul 2>nul
    if %errorlevel%==0 (
        start "" pythonw -m spacebuds_z
        exit /b 0
    )
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -m spacebuds_z %*
    goto :done
)

where python >nul 2>nul
if %errorlevel%==0 (
    python -m spacebuds_z %*
    goto :done
)

echo Error: Python 3.10+ not found. Download it from https://www.python.org/downloads/
pause
exit /b 1

:done
if %errorlevel% neq 0 pause
endlocal
