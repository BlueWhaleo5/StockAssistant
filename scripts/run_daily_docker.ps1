# Thay cho run_daily.ps1 khi chạy pipeline bằng Docker (Windows Task Scheduler).
# Program: powershell.exe
# Arguments: -ExecutionPolicy Bypass -File "D:\Code\StockAssistant\scripts\run_daily_docker.ps1"
# Chỉ dùng MỘT trong hai script (run_daily.ps1 hoặc script này), không bật cả hai.
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location (Split-Path $PSScriptRoot -Parent)

# Docker Desktop phải đang chạy; nếu chưa thì báo lỗi rõ ràng thay vì treo.
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker chưa chạy. Mở Docker Desktop (hoặc bật tự khởi động cùng Windows) rồi chạy lại."
    exit 2
}

docker compose run --rm pipeline
exit $LASTEXITCODE
