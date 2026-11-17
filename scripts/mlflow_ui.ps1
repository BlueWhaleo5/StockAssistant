# Mở giao diện MLflow xem lịch sử thí nghiệm nghiên cứu: http://127.0.0.1:5000 (chỉ máy này truy cập được).
# Dùng môi trường riêng .venv-mlflow; không liên quan đến .venv chạy pipeline thật. Dừng bằng Ctrl+C.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force mlflow-data | Out-Null
& ".\.venv-mlflow\Scripts\mlflow.exe" server `
    --backend-store-uri "sqlite:///mlflow-data/mlflow.db" `
    --default-artifact-root "mlflow-data/artifacts" `
    --host 127.0.0.1 --port 5000
