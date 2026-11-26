#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$AppArgs
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcDir = Join-Path $ScriptDir 'src'
$env:PYTHONPATH = if ($env:PYTHONPATH) { "$SrcDir;$env:PYTHONPATH" } else { $SrcDir }
$env:PYTHONUTF8 = '1'

$pyCmd = Get-Command py -ErrorAction SilentlyContinue
if ($pyCmd) {
    & $pyCmd.Source -3 -m spacebuds_z @AppArgs
    exit $LASTEXITCODE
}

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if ($pythonCmd) {
    & $pythonCmd.Source -m spacebuds_z @AppArgs
    exit $LASTEXITCODE
}

Write-Error 'Python 3.10+ was not found in PATH. Install it from https://www.python.org/downloads/'
exit 1
