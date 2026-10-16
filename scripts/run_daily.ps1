# Dùng cho Windows Task Scheduler (Giai đoạn 4).
# Program: powershell.exe
# Arguments: -ExecutionPolicy Bypass -File "D:\Code\StockAssistant\scripts\run_daily.ps1"
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location (Split-Path $PSScriptRoot -Parent)
& ".\.venv\Scripts\python.exe" daily_run.py
exit $LASTEXITCODE