# StockAssistant

[Kiểm chứng cá nhân · 2–10 triệu đồng, tối đa một mã](docs/PERSONAL.md)

[P35–P40 · Hiệu quả so với VN30 và giới hạn vốn](docs/RELATIVE.md)

[P29–P34 · Kỳ nắm giữ, chi phí và độ ổn định](docs/FRONTIER.md)

[P23–P28 · Khớp lệnh, hiệu chỉnh và kiểm định tiếp theo](docs/TRIALS.md)

[P16–P22 · Độ tin cậy, chi phí giao dịch và 24 sổ mô phỏng](docs/RELIABILITY.md)

[Sáu phép kiểm tra độ ổn định và giai đoạn cuối năm](docs/ROBUSTNESS.md)

[Hướng dẫn kiểm định lịch sử với mã từng rời sàn, dòng tiền và báo cáo quý](docs/HISTORICAL_VALIDATION.md)

Nền tảng nghiên cứu định lượng cổ phiếu Việt Nam (HOSE). Mô hình chính xếp hạng lợi nhuận tương đối 10 phiên. Điểm xếp hạng không phải xác suất tăng giá. Pipeline cuối ngày chạy sổ giả lập, có thể gửi báo cáo qua các kênh đã cấu hình.

## Phòng nghiên cứu

[Hướng dẫn, dữ liệu đầu vào và giới hạn](docs/QUANT_LAB.md). Các lệnh sau chạy riêng với sổ tiền ảo.

```powershell
python -m pip install -e ".[dev]"
python -m src.research.lab --demo
python -m streamlit run dashboard/app.py
```

Mở tab **Nghiên cứu**. Dùng `--cached` với dữ liệu đã tải (mô phỏng gần đúng) hoặc `--input data/execution/hose.parquet` với giá chưa điều chỉnh, quyền và thanh khoản mở cửa. Mỗi lần chạy tạo thư mục riêng trong `reports/lab`. Tham số mặc định khớp lệnh đã thay đổi. Không so trực tiếp báo cáo cũ với kết quả mới.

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
| Train và đánh giá mô hình xếp hạng | `python -m src.research.run data` rồi `python -m src.research.run model` |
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
| Truy vấn SQL có tên (RankIC thực tế, kết quả theo tuần, chuỗi lần chạy lỗi) | `python -m src.storage.queries live_ic` (xem `src/storage/sql/*.sql`) |
| Kiểm tra như CI: lint, kiểu, test | `ruff check`, `mypy`, `pytest` (cài: `pip install -e ".[dev]"`) |
| Chạy test | `pytest -q` |
| MLflow: xem lịch sử thí nghiệm nghiên cứu (chạy trong môi trường riêng `.venv-mlflow`, tách khỏi `.venv` chạy thật) | `scripts\mlflow_ui.ps1` rồi mở http://127.0.0.1:5000; nạp lại báo cáo cũ: `.venv-mlflow\Scripts\python.exe scripts\mlflow_backfill.py`. Chi tiết: `docs/MLFLOW.md` |
| Airflow (điều phối pipeline thành từng bước, có thử lại và giao diện web) | `python scripts/airflow_env.py` (tạo bí mật, lần đầu) rồi `docker compose -f airflow/docker-compose.yml up -d --build`; giao diện tại http://127.0.0.1:8080, tài khoản trong `airflow/.env`. DAG `stock_daily` tạo ra ở trạng thái tạm dừng; chỉ bật khi đã tắt lịch cũ (Task Scheduler). Chi tiết: `airflow/README.md` |
| Chạy riêng một bước pipeline (cho debug) | `python -m src.pipeline.steps <bước> --run-key <khoá>` |
| Chạy bằng Docker: pipeline / tình hình / dashboard / kiểm tra | `docker compose run --rm pipeline`, `docker compose run --rm status`, `docker compose up -d dashboard` (127.0.0.1:8501), `docker compose run --rm check`. Nếu dùng bản Docker thì lịch chạy gọi `scripts/run_daily_docker.ps1` thay cho `run_daily.ps1`, không bật cả hai |

Kế hoạch chi tiết: [docs/PLAN.md](docs/PLAN.md). Cấu hình: `config/settings.yaml`.
