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
| Cập nhật danh sách mã HOSE | `python -m src.data.universe` (`--force` để chụp lại ngay) |
| Cập nhật dữ liệu | `python -m src.data.fetch` |
| Kiểm tra dữ liệu | `python -m src.data.quality` (`--verbose` để in mọi mã) |
| Lọc mã đột biến | `python -m src.screener.scan` (`--date YYYY-MM-DD` cho ngày trong quá khứ) |
| Tạo đặc trưng | `python -m src.features.build` |
| Train mô hình | `python -m src.models.train` |
| Backtest baseline | `python -m src.backtest.run` (ghi `reports/baseline.json`) |
| Backtest bộ lọc đột biến | `python -m src.backtest.screener` (ghi `reports/screener_backtest.json`) |
| Thí nghiệm mô hình | `python -m src.models.experiment` (ghi `reports/phase3_experiments.json`) |
| Chọn thời điểm thị trường | `python -m src.models.timing` (ghi `reports/timing.json`, in tín hiệu hôm nay) |
| Nghiên cứu R1–R4 | `python -m src.research.run all` (từng bước: `data`, `factors`, `model`, `combos`, `robust`, `largecap`; kế hoạch và kết quả trong `docs/RESEARCH_PLAN.md`) |
| Pipeline hằng ngày (dữ liệu → tiền ảo → báo cáo) | `python daily_run.py` (chạy sau 15h) |
| Tiền ảo: khởi tạo / xem tình hình | `python -m src.paper.live init` (`--reset` để làm lại) / `python -m src.paper.live status` |
| Dashboard | `streamlit run dashboard/app.py` |
| Chạy test | `pytest -q` |

Kế hoạch chi tiết: [docs/PLAN.md](docs/PLAN.md). Cấu hình: `config/settings.yaml`.
