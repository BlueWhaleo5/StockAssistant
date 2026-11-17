# Phụ lục E. Bản đồ mã nguồn

Bảng tra nhanh: mỗi file của dự án chứa khái niệm nào và được giải thích ở chương nào.

| File | Nội dung chính | Chương |
|---|---|---|
| `config/settings.yaml` | Mọi tham số nghiệp vụ: mã, vốn, phí, ngưỡng, tiền ảo, lịch | 2, 4 |
| `src/config.py` | Nạp cấu hình và `.env` | 4 |
| `src/data/sources/__init__.py` | `get_daily`: chuẩn hoá dữ liệu nguồn; `_sanity`: từ chối dữ liệu vô lý | 4, 10 |
| `src/data/sources/_http.py` | HTTP an toàn: danh sách máy chủ cho phép, TLS, giới hạn kích thước, retry | 10 |
| `src/data/sources/kbs.py`, `vci.py` | Hai nguồn dữ liệu; danh sách mã và trạng thái từ VCI | 4 |
| `src/data/fetch.py` | Tải tăng dần, chồng lấn 10 ngày, tự tải lại khi giá điều chỉnh | 2, 4 |
| `src/data/universe.py` | Ảnh chụp danh sách mã HOSE, phân loại trạng thái | 2, 4 |
| `src/data/quality.py` | Kiểm tra chất lượng dữ liệu | 4 |
| `src/features/build.py` | `clean_ohlc`, `fill_sessions`, 22 đặc trưng, `add_label` mở cửa → mở cửa | 4, 6 |
| `src/screener/scan.py` | Bộ lọc đột biến và điều kiện an toàn (nay dùng để cảnh báo) | 5 |
| `src/backtest/run.py` | Mô phỏng một mã, chỉ số hiệu quả, baseline | 3, 7 |
| `src/backtest/screener.py` | `Panel`, `forward_returns`, backtest bộ lọc Giai đoạn 2.5 | 5, 7 |
| `src/models/train.py` | `walk_forward_splits`, dừng sớm theo thời gian | 7, 8 |
| `src/models/experiment.py` | Thí nghiệm tổ hợp Giai đoạn 3; chặn trùng tên cột tương lai | 6, 8 |
| `src/models/timing.py` | Hướng A: chọn thời điểm thị trường | 8 |
| `src/research/factors.py` | 17 yếu tố và chiều kỳ vọng | 5 |
| `src/research/analysis.py` | RankIC, 5 nhóm, vòng quay, t-stat không chồng lấn | 3, 5 |
| `src/research/model.py` | Nhãn xếp hạng, LightGBM walk-forward, train mô hình mới nhất | 6, 8 |
| `src/research/portfolio.py` | `simulate_topk`, `deflated_sharpe` | 3, 7, 9 |
| `src/research/run.py` | Chạy R1–R4, độ bền, nhóm mã lớn, vốn | 5, 7, 9 |
| `src/paper/engine.py` | Sổ lệnh ảo `Book`: `fill`, `mark`, `decide` | 10 |
| `src/paper/live.py` | Tiền ảo hằng ngày, train lại, lưu dự đoán, RankIC thực tế, báo cáo | 8, 10 |
| `src/storage/db.py`, `backup.py` | Bảng SQLite; sao lưu có kiểm tra toàn vẹn | 4, 10 |
| `src/notify/channels.py` | Thông báo đa kênh (email, ntfy, Teams, Slack, Discord, WhatsApp, Telegram); chỉ HTTPS, che bí mật | 10, 15 |
| `src/utils/safety.py` | Kiểm tra mã, che bí mật, pickle có mã băm | 10 |
| `src/utils/logging.py` | Log xoay vòng; `LOG_FILE` | 10 |
| `daily_run.py` | Pipeline hằng ngày, khoá, cảnh báo sức khoẻ, sao lưu | 10 |
| `dashboard/app.py` | Dashboard Streamlit 5 tab | 10 |
| `tests/` | 222 test: chống rò rỉ, mô phỏng, tiền ảo, an toàn, SQL, bước pipeline, thông báo | 6, 7, 10, 15 |
| `src/paper/weekly.py` | Báo cáo tuần: danh mục, RankIC thực tế, độ lệch dữ liệu (PSI), vận hành | 10, 15 |
| `src/pipeline/steps.py` | Mười bước của pipeline, chạy độc lập cho Airflow; mã thoát 99 = bỏ qua | 15 |
| `src/storage/queries.py`, `src/storage/sql/*.sql` | Truy vấn SQL có tên: `live_ic`, `equity_weekly`, `run_streaks` | 15 |
| `src/data/former.py` | Mã đã rời HOSE: tải, suy ra sàn theo biên độ và bước giá (P3) | 14 |
| `src/data/flows.py` | Dòng tiền khối ngoại và số liệu phiên từ VCI IQ (P1) | 14 |
| `src/data/fundamentals.py` | Báo cáo tài chính quý kèm ngày công bố (P2) | 14 |
| `src/research/survivorship.py` | Sai lệch sống sót, ba biến thể dữ liệu (P3) | 14 |
| `src/research/distribution.py` | Phân phối kết quả qua nhiều nhóm seed, so theo cặp, kiểm định dấu | 14 |
| `src/research/flow_factors.py`, `fundamental_factors.py`, `p2b.py`, `sectors.py` | Các thí nghiệm P1, P2, P2b, P7 | 14 |
| `src/research/tracking.py` | Lớp bao MLflow; không làm gì khi thiếu thư viện | 15 |
| `src/utils/console.py` | UTF-8 cho console Windows | 15 |
| `pyproject.toml` | Cấu hình pytest, ruff, mypy và đóng gói | 15 |
| `.github/workflows/ci.yml` | CI: ruff, mypy, pytest, build Docker | 15 |
| `Dockerfile`, `docker-compose.yml` | Ảnh chạy và ảnh dev; bốn dịch vụ | 15 |
| `airflow/` | Ảnh và compose của Airflow; DAG `stock_daily` | 15 |
| `scripts/mlflow_backfill.py`, `mlflow_ui.ps1`, `airflow_env.py` | Nạp lại thí nghiệm cũ vào MLflow, mở giao diện, sinh bí mật Airflow | 15 |
| `docs/PLAN.md`, `docs/RESEARCH_PLAN.md` | Kế hoạch, kết quả, nhật ký quyết định | 1 |
| `docs/handbook/` | Tài liệu này: chương Markdown, hình, bài tập, công cụ dựng PDF | |
