#Requires -Version 5.1
# Builds a standalone browser-free Python Windows .exe (dist\windows\SpaceBudsZ-Control.exe) using PyInstaller.
# Runs natively with Python's built-in tkinter OLED GUI — NO Chrome, NO Edge, NO WebView needed.
$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $ScriptDir

$pyCmd = Get-Command py -ErrorAction SilentlyContinue
$pythonExe = if ($pyCmd) { $pyCmd.Source } else { (Get-Command python -ErrorAction Stop).Source }
$pyArgs = if ($pyCmd) { @('-3') } else { @() }

& $pythonExe @pyArgs -m pip install --upgrade pyinstaller
& $pythonExe @pyArgs -m PyInstaller `
    --noconfirm `
    --onefile `
    --windowed `
    --distpath "dist\windows" `
    --icon "assets\icons\app.ico" `
    --name "SpaceBudsZ-Control" `
    --paths "src" `
    --add-data "src\spacebuds_z\web;spacebuds_z\web" `
    --add-data "assets\icons\app.ico;assets\icons" `
    "src\spacebuds_z\__main__.py"

Write-Host "Built standalone pure-Python Windows executable: $(Join-Path $ScriptDir 'dist\windows\SpaceBudsZ-Control.exe')" -ForegroundColor Green
