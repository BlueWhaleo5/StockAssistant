# Thiet lap moi truong lan dau. Chay tu thu muc goc du an:
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location (Split-Path $PSScriptRoot -Parent)

function Invoke-Step([string]$Name, [scriptblock]$Cmd) {
    Write-Host "==> $Name" -ForegroundColor Cyan
    & $Cmd
    if ($LASTEXITCODE -ne 0) {
        Write-Host "LOI o buoc: $Name (exit code $LASTEXITCODE). Dung lai." -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

if (-not (Test-Path ".venv")) {
    Invoke-Step "Tao moi truong ao" {
        if (Get-Command py -ErrorAction SilentlyContinue) { py -3.11 -m venv .venv } else { python -m venv .venv }
    }
}
$py = ".\.venv\Scripts\python.exe"
Invoke-Step "Kiem tra phien ban Python" { & $py --version }
Invoke-Step "Nang cap pip" { & $py -m pip install --upgrade pip }
Invoke-Step "Cai thu vien" { & $py -m pip install -r requirements.txt }

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Da tao .env, dien kenh thong bao (email, ntfy, Slack, Teams...) roi thu: python -m src.notify"
}

Invoke-Step "Khoi tao database" { & $py -m src.storage.db }
Invoke-Step "Chay test" { & $py -m pytest -q }
Invoke-Step "Kiem tra import" { & $py -c "import pandas, lightgbm, streamlit, yaml; print('Moi truong san sang')" }
