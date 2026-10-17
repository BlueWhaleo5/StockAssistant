# StockAssistant

Hệ thống AI cá nhân dự đoán xác suất tăng giá cổ phiếu trên HOSE, chạy tự động sau mỗi phiên và gửi tín hiệu qua Telegram.

Đây là công cụ nghiên cứu cá nhân, không phải khuyến nghị đầu tư.

## Bắt đầu

```powershell
cd D:\Code\StockAssistant
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
code .
```

## Lệnh thường dùng

| Việc | Lệnh |
|---|---|
| Cập nhật dữ liệu | `python -m src.data.fetch` |
| Kiểm tra dữ liệu | `python -m src.data.quality` |
| Tạo đặc trưng | `python -m src.features.build` |
| Train mô hình | `python -m src.models.train` |
| Backtest baseline | `python -m src.backtest.run` (ghi `reports/baseline.json`) |
| Pipeline hằng ngày | `python daily_run.py` |
| Dashboard | `streamlit run dashboard/app.py` |
| Chạy test | `pytest -q` |

Kế hoạch chi tiết: [docs/PLAN.md](docs/PLAN.md). Cấu hình: `config/settings.yaml`.
