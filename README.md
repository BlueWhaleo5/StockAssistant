# StockAssistant

Hệ thống AI cá nhân dự đoán xác suất tăng giá cổ phiếu trên HOSE, chạy tự động sau mỗi phiên và gửi báo cáo qua email, ntfy, Slack, Teams, Discord, WhatsApp hoặc Telegram (kênh nào điền trong `.env` thì gửi kênh đó).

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
| P3: mã đã rời HOSE (sai lệch sống sót) | `python -m src.data.former fetch` → `classify` → `validate`; rồi `python -m src.research.survivorship` (ghi `reports/research/survivorship.json`) |
| Phân phối kết quả qua nhiều nhóm seed (dùng khi so sánh cấu hình) | `python -m src.research.distribution --variant full --groups 10` |
| P1: dòng tiền khối ngoại | `python -m src.data.flows fetch` rồi `python -m src.research.flow_factors` (ghi `reports/research/p1_flows.json`) |
| P2: chỉ số cơ bản (báo cáo quý có ngày công bố) | `python -m src.data.fundamentals fetch` rồi `python -m src.research.fundamental_factors` (ghi `reports/research/p2_fundamentals.json`) |
| P2b: yếu tố cơ bản dạng thứ hạng / kết hợp tuyến tính | `python -m src.research.p2b` (ghi `reports/research/p2b.json`) |
| P7: ràng buộc ngành | `python -m src.research.sectors` (ghi `reports/research/p7_sectors.json`) |
| Pipeline hằng ngày (dữ liệu → tiền ảo → báo cáo) | `python daily_run.py` (chạy sau 15h) |
| Tiền ảo: khởi tạo / xem tình hình | `python -m src.paper.live init` (`--reset` để làm lại) / `python -m src.paper.live status` |
| Báo cáo tuần (pipeline tự gửi khi tuần khép lại, lưu `reports/weekly/`) | `python -m src.paper.weekly` (`--week 2026-W45`, `--notify`) |
| Dashboard (chỉ mở được trên máy này, 127.0.0.1) | `streamlit run dashboard/app.py` |
| Thử gửi thông báo qua mọi kênh đã điền | `python -m src.notify` |
| Sao lưu cơ sở dữ liệu (pipeline tự làm sau mỗi lần chạy thành công, giữ 30 bản trong `data/backups/`) | `python -m src.storage.backup` |
| Cài đúng phiên bản thư viện đã kiểm chứng | `pip install -r requirements.lock` |
| Chạy test | `pytest -q` |

Kế hoạch chi tiết: [docs/PLAN.md](docs/PLAN.md). Cấu hình: `config/settings.yaml`.
