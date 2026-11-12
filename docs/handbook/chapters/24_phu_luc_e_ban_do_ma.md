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
| `src/notify/telegram.py` | Gửi tin nhắn an toàn, che token | 10 |
| `src/utils/safety.py` | Kiểm tra mã, che bí mật, pickle có mã băm | 10 |
| `src/utils/logging.py` | Log xoay vòng; `LOG_FILE` | 10 |
| `daily_run.py` | Pipeline hằng ngày, khoá, cảnh báo sức khoẻ, sao lưu | 10 |
| `dashboard/app.py` | Dashboard Streamlit 5 tab | 10 |
| `tests/` | 157 test: chống rò rỉ, mô phỏng, tiền ảo, an toàn | 6, 7, 10 |
| `docs/PLAN.md`, `docs/RESEARCH_PLAN.md` | Kế hoạch, kết quả, nhật ký quyết định | 1 |
| `docs/handbook/` | Tài liệu này: chương Markdown, hình, bài tập, công cụ dựng PDF | |
