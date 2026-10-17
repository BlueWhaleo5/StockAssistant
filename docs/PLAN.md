# Kế hoạch xây dựng StockAssistant

## 1. Mục tiêu và phạm vi

**Mục tiêu:** một hệ thống chạy cho riêng bạn, sau mỗi phiên giao dịch tự động ước lượng xác suất từng mã tăng hơn 2% trong 5 phiên tới và gửi tín hiệu qua Telegram.

**Trong phạm vi phiên bản đầu:** 5 mã (FPT, VCB, HPG, MWG, VNM) và VN-Index, dữ liệu ngày từ 2018, một mô hình LightGBM, backtest có phí, pipeline hằng ngày, dashboard đơn giản, paper trading.

**Ngoài phạm vi (để sau khi chứng minh hiệu quả):** dữ liệu trong phiên, tin tức và NLP, deep learning, tự động đặt lệnh, nhiều người dùng.

## 2. Kiến trúc

```mermaid
flowchart LR
    A[KBS / VCI API] --> B[src/data/fetch.py]
    B --> C[(data/raw/*.parquet)]
    C --> D[src/data/quality.py]
    C --> E[src/features/build.py]
    E --> F[(data/processed/features.parquet)]
    F --> G[src/models/train.py]
    G --> H[(models/*.pkl)]
    F --> I[src/backtest/run.py]
    H --> J[src/models/predict.py]
    F --> J
    J --> K[(data/stock.db)]
    J --> L[src/notify/telegram.py]
    K --> M[dashboard/app.py]
    N[daily_run.py] -. điều phối .-> B & E & J & L
```

Nguyên tắc: mỗi bước đọc file đầu vào và ghi file đầu ra cố định, nên có thể chạy và kiểm tra từng bước riêng lẻ.

## 3. Cấu trúc thư mục

```
StockAssistant/
├── config/settings.yaml      Tham số nghiệp vụ (mã, phí, ngưỡng, lịch chạy)
├── .env / .env.example       Token, bí mật (không commit .env)
├── data/
│   ├── raw/                  <SYMBOL>.parquet, dữ liệu gốc đã chuẩn hoá cột
│   ├── processed/            features.parquet
│   └── stock.db              SQLite: runs, predictions, paper_trades
├── docs/PLAN.md              Tài liệu này
├── notebooks/                Khám phá dữ liệu; logic ổn định thì chuyển vào src/
├── src/
│   ├── config.py             Nạp settings và .env
│   ├── utils/logging.py      Logger ra console và logs/app.log
│   ├── data/                 fetch.py, quality.py
│   ├── features/build.py     Chỉ báo kỹ thuật và nhãn
│   ├── models/               train.py, predict.py
│   ├── backtest/run.py       Mô phỏng giao dịch và chỉ số
│   ├── notify/telegram.py    Gửi tin nhắn
│   └── storage/db.py         Schema và kết nối SQLite
├── daily_run.py              Pipeline hằng ngày
├── dashboard/app.py          Streamlit
├── models/                   Mô hình đã train, đặt tên theo phiên bản
├── reports/                  Kết quả backtest, metrics JSON
├── logs/                     app.log xoay vòng
├── scripts/                  setup.ps1, run_daily.ps1
├── tests/                    pytest
└── .vscode/                  Interpreter, debug config, extension gợi ý
```

## 4. Quy ước

**Dữ liệu thô:** cột `date, open, high, low, close, volume`, `date` kiểu datetime, sắp xếp tăng dần, không trùng ngày. Đơn vị giá giữ nguyên theo nguồn (nghìn đồng với VCI) và ghi chú lại nếu đổi nguồn.

**Bảng đặc trưng:** dạng dài, mỗi dòng là một cặp `(date, symbol)`. Cột `label` để trống (NaN) ở `horizon_days` phiên cuối vì chưa biết tương lai.

**Phiên bản mô hình:** `lgbm_YYYYMMDD_<git-short-hash>`, lưu kèm `reports/<version>_metrics.json` gồm tham số, khoảng dữ liệu train và chỉ số backtest.

**Git:** mỗi giai đoạn một nhánh `phase-N-<tên>`, merge vào `main` khi đạt tiêu chí hoàn thành. Commit message tiếng Việt hoặc Anh đều được, miễn nhất quán.

**Cấu hình:** mọi con số nghiệp vụ (phí, ngưỡng, danh sách mã) nằm trong `settings.yaml`. Nếu thấy số "cứng" trong code, chuyển nó vào config.

## 5. Chi tiết từng giai đoạn

### Giai đoạn 0: Môi trường (1–2 ngày)

Công việc:
1. Cài Python 3.11 (tick "Add to PATH") và VS Code.
2. Giải nén bộ khung vào `D:\Code\StockAssistant`.
3. Chạy `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`. Script tạo `.venv`, cài thư viện, tạo `.env`, khởi tạo database và chạy test.
4. Mở thư mục bằng VS Code, cài các extension được gợi ý, chọn interpreter `.venv`.
5. `git init`, commit đầu tiên.

Hoàn thành khi: `pytest -q` báo 3 test đạt và dòng "Môi trường sẵn sàng" hiện ra.

### Giai đoạn 1: Dữ liệu (khoảng 1 tuần)

File: `src/data/fetch.py`, `src/data/quality.py`, `tests/test_fetch.py`, `tests/test_quality.py`.

Công việc:
1. Thử vnstock trong notebook trước để xem đúng tên cột và đơn vị trả về, vì API thư viện này thay đổi giữa các phiên bản.
2. `fetch_history(symbol, start, end)`: gọi vnstock, đổi tên cột về chuẩn, ép kiểu, sắp xếp. Bọc retry 3 lần, nghỉ 2 giây giữa các lần.
3. `update_symbol(symbol, full)`: đọc Parquet hiện có, tải từ ngày cuối trừ 5 ngày (để ghi đè dữ liệu có thể đã được điều chỉnh), ghép, bỏ trùng theo `date` giữ bản mới, ghi lại.
4. `quality.check(df)`: cảnh báo ngày trùng, giá ≤ 0, `high < low`, biến động ngày vượt ±7% với HOSE (trừ ngày điều chỉnh quyền), khoảng trống trên 7 ngày lịch.
5. Đối chiếu thủ công 2–3 mốc giá với website công ty chứng khoán để xác nhận giá đã điều chỉnh cổ tức và tách cổ phiếu.
6. Test: dùng DataFrame giả lập để kiểm tra logic ghép và bỏ trùng, không gọi mạng trong test.

Hoàn thành khi: `python -m src.data.fetch` cập nhật đủ 6 mã, chạy lại lần hai báo "+0 dòng", `quality` không còn cảnh báo chưa giải thích được.

### Giai đoạn 2: Đặc trưng và baseline (khoảng 1 tuần)

File: `src/features/build.py`, `src/backtest/run.py` (phần simulate và metrics), `tests/test_features.py`, `tests/test_backtest.py`.

Đặc trưng ban đầu:

| Nhóm | Đặc trưng |
|---|---|
| Lợi suất | ret_1, ret_5, ret_20 |
| Xu hướng | close/MA20 − 1, close/MA50 − 1, MA20/MA50 − 1 |
| Động lượng | RSI14, MACD histogram |
| Rủi ro | độ lệch chuẩn ret_1 trong 20 phiên |
| Khối lượng | volume / trung bình volume 20 phiên |
| Tương đối | ret_5 của mã − ret_5 của VN-Index |

Công việc:
1. Viết `add_indicators`, `add_relative_to_index`, `add_label` thuần pandas, không cần thư viện chỉ báo.
2. Test chống rò rỉ: cắt dữ liệu tại ngày t, tính đặc trưng, so với đặc trưng tính trên toàn bộ dữ liệu tại ngày t. Hai kết quả phải bằng nhau.
3. Viết `simulate()`: vào lệnh ở giá mở cửa phiên sau ngày có tín hiệu, giữ tối thiểu `min_hold_days`, trừ phí hai chiều và thuế bán.
4. Viết `metrics()`: total_return, CAGR, max_drawdown, Sharpe (năm hoá với 250 phiên), win_rate, n_trades.
5. Chạy baseline mua và giữ, MA20/MA50, ghi `reports/baseline.json`.

Hoàn thành khi: test chống rò rỉ đạt, có bảng baseline cho 5 mã.

Trạng thái (2026-10-17): đã xong. Test chống rò rỉ kiểm tra mọi đặc trưng tại nhiều ngày cắt, kể cả khi mã thiếu phiên; đã thử cài rò rỉ giả và test bắt được. `simulate()` được kiểm bằng tính tay (mua và giữ khớp 6 chữ số) và bất biến trên dữ liệu ngẫu nhiên. Lưu ý cho Giai đoạn 3: nhãn tính từ giá đóng cửa ngày t nhưng lệnh khớp ở giá mở cửa t+1; quy tắc thoát (theo tín hiệu hay sau đúng `horizon_days`) cần thống nhất với paper trading.

### Giai đoạn 3: Mô hình và backtest (2–3 tuần)

File: `src/models/train.py`, `notebooks/03_model_review.ipynb`.

Công việc:
1. `walk_forward_splits`: train 3 năm, test 6 tháng, trượt 6 tháng. Bỏ `horizon_days` phiên cuối của mỗi tập train (khoảng đệm) để nhãn không chồng lấn sang tập test.
2. Train LightGBM với tham số vừa phải (num_leaves 15–31, learning_rate 0,05, 200–500 cây, early stopping trên phần cuối tập train).
3. Gom dự đoán out-of-sample của mọi fold, chuyển thành tín hiệu khi xác suất trên `prob_threshold`.
4. Backtest tín hiệu mô hình bằng chính `simulate()` của Giai đoạn 2.
5. So sánh với baseline, xem feature importance, thử 2–3 mức `prob_threshold`.
6. Ghi nhận kết quả vào mục Nhật ký quyết định bên dưới.

Điểm quyết định: nếu mô hình không thắng baseline sau phí, quay lại Giai đoạn 2 (thêm hoặc bỏ đặc trưng, đổi horizon, đổi ngưỡng) thay vì tăng độ phức tạp mô hình.

Hoàn thành khi: có `models/<version>.pkl` và `reports/<version>_metrics.json`, kết luận rõ thắng hay thua baseline.

### Giai đoạn 4: Pipeline và dashboard (khoảng 1 tuần)

File: `src/models/predict.py`, `daily_run.py`, `src/notify/telegram.py`, `dashboard/app.py`, `scripts/run_daily.ps1`.

Công việc:
1. `predict_today`: nạp mô hình mới nhất, lấy dòng đặc trưng của phiên cuối, trả về xác suất và tín hiệu.
2. `daily_run.py`: ghi một dòng `runs` trạng thái running, chạy lần lượt các bước, nếu phiên cuối không đổi so với lần chạy trước thì ghi `skipped` và dừng. Bọc toàn bộ trong try/except, lỗi thì gửi Telegram báo lỗi.
3. Cập nhật `actual_return` cho các dự đoán đã đủ `horizon_days` phiên.
4. Tạo bot bằng BotFather, điền `TELEGRAM_BOT_TOKEN` và `TELEGRAM_CHAT_ID` vào `.env`.
5. Task Scheduler: trigger hằng tuần thứ Hai đến thứ Sáu 15:30, action `powershell.exe -ExecutionPolicy Bypass -File "D:\Code\StockAssistant\scripts\run_daily.ps1"`, tick "Run whether user is logged on or not".
6. Dashboard: tín hiệu hôm nay, biểu đồ giá với điểm tín hiệu, bảng dự đoán so với thực tế, chỉ số backtest.

Hoàn thành khi: 5 phiên liên tiếp chạy tự động, mỗi phiên có tin nhắn và dòng `runs` thành công.

### Giai đoạn 5: Paper trading (tối thiểu 3 tháng)

Công việc:
1. Ghi tiêu chí hiệu quả (mục 7) vào mục Nhật ký quyết định trước ngày bắt đầu.
2. Mỗi tín hiệu mua tạo một dòng `paper_trades`, đóng sau `horizon_days` phiên.
3. Cuối tuần: so lợi nhuận paper trading với kết quả backtest cùng kỳ dài tương đương.
4. Đầu tháng: retrain với dữ liệu mới, ghi phiên bản mới, không xoá phiên bản cũ.

## 6. Rủi ro và cách xử lý

| Rủi ro | Dấu hiệu | Cách xử lý |
|---|---|---|
| KBS hoặc VCI đổi API, nguồn lỗi | fetch báo lỗi, cột khác | Mỗi nguồn cô lập trong `src/data/sources/`, tự chuyển sang nguồn dự phòng, `probe` để đối chiếu |
| Rò rỉ dữ liệu tương lai | Backtest đẹp bất thường (Sharpe trên 2) | Test chống rò rỉ, khoảng đệm giữa train và test |
| Overfitting | Kết quả dao động mạnh giữa các fold | Giảm độ phức tạp, ít đặc trưng hơn, nhìn kết quả từng fold |
| Chi phí bị đánh giá thấp | Lợi nhuận biến mất khi tăng phí nhẹ | Chạy lại backtest với phí gấp đôi, kết quả vẫn phải dương |
| Máy tắt lúc chạy lịch | Thiếu dòng `runs` | Task Scheduler "Run as soon as possible after a scheduled start is missed" |

## 7. Tiêu chí để mở rộng

Đạt cả bốn mới tính đến thêm mã, thêm dữ liệu hoặc dùng vốn thật nhỏ:

1. Paper trading đủ 3 tháng trở lên.
2. Thắng mua và giữ VN-Index sau phí.
3. Max drawdown dưới 15%.
4. Bỏ 2 lệnh lãi lớn nhất, kết quả vẫn dương.

## 8. Nhật ký quyết định

Ghi mỗi quyết định quan trọng một dòng để sau này biết vì sao hệ thống như hiện tại.

| Ngày | Quyết định | Lý do | Kết quả |
|---|---|---|---|
| | Khởi tạo dự án với 5 mã, horizon 5 phiên, ngưỡng 2% | Thanh khoản cao, phù hợp T+2 | |
| 2026-10-16 | Nguồn chính KBS, dự phòng VCI | Hai nguồn khớp giá đóng cửa (lệch ≤ 0,031%), KBS khớp khối lượng VN-Index không gồm thoả thuận | Đã xác minh bằng probe |
| 2026-10-16 | Giữ nguyên dữ liệu gốc; làm sạch OHLC và không điền phiên 2018-01-24 ở bước tạo đặc trưng | 11 lỗi nhỏ từ nguồn, ảnh hưởng không đáng kể | Áp dụng ở Giai đoạn 2 |
| 2026-10-17 | MACD histogram chia cho giá đóng cửa | Giá giữa các mã chênh nhau hơn 10 lần, mô hình train chung cần đặc trưng không phụ thuộc mức giá | Áp dụng trong `add_indicators` |
| 2026-10-17 | Backtest: vào/ra ở giá mở cửa phiên sau tín hiệu, giữ tối thiểu 2 phiên, dồn toàn bộ vốn một mã, đóng vị thế còn mở ở giá đóng cửa phiên cuối | Đơn giản, sát thực tế T+2; VN-Index mua và giữ không phí làm mốc | Baseline 2018-01 → 2026-10: VN-Index +70,6% (MaxDD 45%). MA20/50 chỉ hơn mua và giữ ở MaxDD, thua về tổng lợi nhuận ở 4/5 mã. Chi tiết `reports/baseline.json` |