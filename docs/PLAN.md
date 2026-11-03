# Kế hoạch xây dựng StockAssistant

## 1. Mục tiêu và phạm vi

**Mục tiêu:** một hệ thống **gợi ý** chạy cho riêng bạn. Sau mỗi phiên giao dịch, hệ thống quét toàn bộ cổ phiếu HOSE, tìm các mã có dòng tiền hoặc giá biến động đột biến, ước lượng xác suất từng ứng viên tăng hơn 2% trong 5 phiên tới, rồi gửi vài gợi ý tốt nhất kèm lý do qua Telegram. Bạn tự quyết định và tự đặt lệnh, hệ thống không đặt lệnh.

**Bối cảnh vốn:** vốn thật ban đầu tối đa 2 triệu đồng. Hệ quả:
- Mỗi lúc chỉ giữ được 1 mã, nên giả định "dồn toàn bộ vốn vào một mã" của backtest khớp với thực tế.
- HOSE giao dịch lô chẵn 100 cổ phiếu, nên chỉ mua được mã có giá ≤ vốn / 100 (khoảng 20 nghìn đồng). Mã đắt hơn phải mua lô lẻ (1–99 cổ phiếu), loại này thanh khoản kém và giá khớp thường bất lợi. Theo giá ngày 2026-10-16, cả 5 mã ban đầu đều cần trên 2 triệu cho 100 cổ phiếu.
- Lãi tính bằng tiền rất nhỏ. Mục tiêu giai đoạn này là kiểm chứng hệ thống bằng tiền thật nhỏ, chưa phải sinh lời.
- Lệnh nhỏ không làm xê dịch giá, nên giao dịch được cả mã vốn hoá nhỏ, với điều kiện bán ra được.

**Trong phạm vi phiên bản hiện tại:**
- Theo dõi toàn bộ cổ phiếu HOSE (khoảng 400 mã) và VN-Index, dữ liệu ngày từ 2018. 5 mã ban đầu (FPT, VCB, HPG, MWG, VNM) giữ lại làm nhóm đối chứng.
- Hai tầng: bộ lọc đột biến theo quy tắc, rồi mô hình LightGBM chấm điểm các mã qua lọc.
- Backtest có phí, pipeline hằng ngày, Telegram, dashboard, paper trading, sau đó dùng vốn thật nhỏ và đặt lệnh tay.

**Ngoài phạm vi (để sau khi chứng minh hiệu quả):** tự động đặt lệnh, dữ liệu trong phiên, tin tức và NLP, deep learning, nhiều người dùng, sàn HNX/UPCoM. Bán khống nằm ngoài phạm vi vì nhà đầu tư cá nhân Việt Nam không làm được.

## 2. Kiến trúc

```mermaid
flowchart LR
    A[KBS / VCI API] --> U[src/data/universe.py]
    U --> UL[(data/universe.parquet)]
    UL --> B[src/data/fetch.py]
    A --> B
    B --> C[(data/raw/*.parquet)]
    C --> D[src/data/quality.py]
    C --> E[src/features/build.py]
    E --> F[(data/processed/features.parquet)]
    F --> S[src/screener/scan.py]
    F --> G[src/models/train.py]
    G --> H[(models/*.pkl)]
    F --> I[src/backtest/run.py]
    S --> J[src/models/predict.py]
    H --> J
    J --> K[(data/stock.db)]
    J --> L[src/notify/telegram.py]
    S --> L
    K --> M[dashboard/app.py]
    N[daily_run.py] -. điều phối .-> U & B & E & S & J & L
```

Luồng hai tầng:
1. **Bộ lọc** (`scan`) dùng quy tắc rõ ràng để chia mã thành ba nhóm: ứng viên mua, theo dõi, cảnh báo giảm. Mã không đạt điều kiện an toàn (thanh khoản, giá vừa vốn, trạng thái giao dịch) sẽ không vào nhóm ứng viên mua.
2. **Mô hình** chỉ chấm điểm các ứng viên mua. Mỗi gợi ý gửi đi đều kèm các cờ đột biến đã kích hoạt, để bạn biết vì sao mã được chọn.

Nguyên tắc: mỗi bước đọc file đầu vào và ghi file đầu ra cố định, nên có thể chạy và kiểm tra từng bước riêng lẻ.

## 3. Cấu trúc thư mục

```
StockAssistant/
├── config/settings.yaml      Tham số nghiệp vụ (mã, vốn, phí, ngưỡng, bộ lọc, lịch chạy)
├── .env / .env.example       Token, bí mật (không commit .env)
├── data/
│   ├── raw/                  <SYMBOL>.parquet, dữ liệu gốc đã chuẩn hoá cột
│   ├── processed/            features.parquet
│   ├── universe.parquet      Danh sách mã HOSE: sàn, ngày niêm yết, trạng thái, ngày chụp
│   └── stock.db              SQLite: runs, scans, predictions, holdings, paper_trades
├── docs/PLAN.md              Tài liệu này
├── notebooks/                Khám phá dữ liệu; logic ổn định thì chuyển vào src/
├── src/
│   ├── config.py             Nạp settings và .env
│   ├── utils/logging.py      Logger ra console và logs/app.log
│   ├── data/                 universe.py, fetch.py, quality.py, sources/
│   ├── features/build.py     Chỉ báo kỹ thuật, đặc trưng đột biến và nhãn
│   ├── screener/scan.py      Bộ lọc đột biến và điều kiện an toàn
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

**Bộ lọc theo thời điểm:** điều kiện lọc tại ngày t chỉ được dùng dữ liệu đến hết ngày t (thanh khoản 20 phiên trước, số phiên đã niêm yết, giá đóng cửa t). Không dùng thông tin của hôm nay để lọc mã trong quá khứ. Riêng sai lệch sống sót (thiếu các mã đã huỷ niêm yết) được chấp nhận và ghi rõ trong báo cáo backtest.

**Lý do tín hiệu:** mỗi gợi ý lưu kèm danh sách cờ đột biến đã kích hoạt, ví dụ `value_spike`, `breakout_20`.

**Phiên bản mô hình:** `lgbm_YYYYMMDD_<git-short-hash>`, lưu kèm `reports/<version>_metrics.json` gồm tham số, khoảng dữ liệu train và chỉ số backtest.

**Git:** mỗi giai đoạn một nhánh `phase-N-<tên>`, merge vào `main` khi đạt tiêu chí hoàn thành. Commit message tiếng Việt hoặc Anh đều được, miễn nhất quán.

**Cấu hình:** mọi con số nghiệp vụ (vốn, phí, ngưỡng, ngưỡng bộ lọc, danh sách mã) nằm trong `settings.yaml`. Nếu thấy số "cứng" trong code, chuyển nó vào config.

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

### Giai đoạn 2.5: Mở rộng toàn HOSE và bộ lọc đột biến (khoảng 2 tuần)

File: `src/data/universe.py`, `src/data/fetch.py`, `src/features/build.py`, `src/screener/scan.py`, `src/backtest/screener.py`, `config/settings.yaml`, `tests/test_universe.py`, `tests/test_screener.py`, `tests/test_screener_backtest.py`, cập nhật `tests/test_features.py`, `tests/test_fetch.py`, `tests/test_sources.py`, `tests/test_config.py`.

Cấu hình mới. Các con số dưới đây là giá trị khởi điểm, sẽ chỉnh sau backtest:

```yaml
capital:
  amount: 2000000            # vốn (đồng)
  lot_size: 100              # lô chẵn HOSE
  allow_odd_lot: false       # true thì cho gợi ý mã giá cao, mua lô lẻ

universe:
  exchange: HOSE
  refresh_days: 7            # chụp lại danh sách mã mỗi tuần
  min_avg_value_20d: 1000000000   # giá trị giao dịch trung bình 20 phiên tối thiểu (1 tỷ đồng)
  min_listed_sessions: 60    # dưới mức này: chỉ theo dõi, không gợi ý mua
  exclude_status: [warning, control, restricted, suspended, unknown]   # không gợi ý mua
  watch_status: [special_limit]   # biên độ đặc biệt (mới niêm yết, giao dịch lại): chỉ theo dõi
  exclude: []                # mã loại trừ tay

screener:
  value_spike_ratio: 3.0     # giá trị giao dịch / trung bình 20 phiên
  price_move: 0.04           # |ret_1| tối thiểu để coi là biến động mạnh
  top_n: 3                   # số gợi ý mua tối đa mỗi ngày
```

`market.symbols` trở thành nhóm đối chứng, không còn là danh sách giao dịch.

Công việc:
1. **Danh sách mã.** Dùng `probe` tìm endpoint danh sách mã của KBS hoặc VCI, gồm mã, sàn, ngày niêm yết và trạng thái (cảnh báo, kiểm soát, hạn chế, tạm ngừng) nếu nguồn có. Nếu nguồn không có trạng thái thì dùng `universe.exclude` để loại tay. Lưu `data/universe.parquet` kèm ngày chụp.

   Trạng thái (2026-11-02): đã xong, `python -m src.data.universe`.
   - Nguồn: VCI `price/symbols/getAll` (danh sách mã) và `price/symbols/getList` (trạng thái giao dịch, số cổ phiếu niêm yết).
   - Ảnh chụp đầu tiên có 408 cổ phiếu HOSE: 375 bình thường, 22 cảnh báo, 4 kiểm soát, 5 hạn chế, 1 tạm ngừng, 1 biên độ đặc biệt.
   - Nguồn không có ngày niêm yết, nên tuổi niêm yết sẽ suy ra từ phiên đầu tiên có giá.
   - Trạng thái chỉ là ảnh chụp hiện tại, nên chỉ dùng cho gợi ý hằng ngày, không dùng trong backtest.
   - Nếu không chụp lại được danh sách, hoặc ảnh mới ít hơn 80% số mã của ảnh cũ, thì giữ ảnh cũ.
2. **Tải dữ liệu nhiều mã.**
   - Lần đầu tải khoảng 400 mã × 9 năm.
   - Giới hạn tốc độ: nghỉ giữa các yêu cầu.
   - Mã nào lỗi thì ghi log rồi chạy tiếp, không dừng cả lượt.
   - Mã niêm yết sau 2018 thì tải từ ngày niêm yết.
   - Lần chạy hằng ngày chỉ tải phần mới.
   - `quality` chạy cho mọi mã nhưng chỉ in tóm tắt. Biên độ ±20% ở phiên đầu niêm yết không tính là lỗi.

   Trạng thái (2026-11-02): đã xong.
   - Tải lần đầu 409 mã (408 cổ phiếu và VN-Index) mất 6 phút, không mã nào lỗi. Lần chạy lại báo "+0 phiên" và mất 8 phút. Nếu thời gian này thành vấn đề ở Giai đoạn 4 thì tải song song.
   - Kết quả `quality`, đều không chặn việc tạo đặc trưng:
     - **Thiếu phiên so với lịch VN-Index:** trung vị chỉ 0,4% số phiên, nhưng 10% số mã thiếu trên 20%. Đó là các mã kém thanh khoản, KBS không trả những ngày không có giao dịch. Bộ lọc thanh khoản sẽ loại các mã này.
     - **high/low không bao open/close:** 298 mã, lỗi nhỏ từ nguồn, đã được `clean_ohlc` xử lý.
     - **Biến động vượt ±7%:** 87 mã, tập trung ở 2018–2022. Đây là các mã từng giao dịch ở UPCoM hoặc HNX (biên độ ±15% hoặc ±10%) trước khi lên HOSE. Đặc trưng trần/sàn ở bước 3 cần xét đến điều này.
     - **Phiên 2018-01-23:** có ở 40 mã nhưng không có trong dữ liệu VN-Index. Lỗi lịch của nguồn, bỏ qua.
   - Ảnh chụp ngày 2026-11-02: 408 mã. Có 251 mã giá ≤ 20 nghìn đồng, 202 mã có giá trị giao dịch trung bình 20 phiên ≥ 1 tỷ. **108 mã đạt cả bốn điều kiện an toàn** (vừa vốn, đủ thanh khoản, trạng thái bình thường, đủ 60 phiên).
3. **Đặc trưng đột biến.** Thêm vào `add_indicators` và giữ test chống rò rỉ cho mọi đặc trưng mới:

   | Nhóm | Đặc trưng |
   |---|---|
   | Dòng tiền | value = close × volume; value / trung bình 20 phiên; value / trung bình 60 phiên |
   | Đột phá | close / max(high của N phiên trước) − 1; close / max(high của 250 phiên trước) − 1 |
   | Trần/sàn | số phiên tăng trần / giảm sàn liên tiếp (xấp xỉ: ret_1 ≥ 6,5% và close = high; ret_1 ≤ −6,5% và close = low) |
   | Khoảng trống giá | open / close phiên trước − 1 |
   | Tuổi niêm yết | số phiên đã giao dịch |
   | Thị trường | VN-Index close/MA50 − 1; tỷ lệ mã HOSE có close trên MA20 (độ rộng thị trường) |

   Trạng thái (2026-11-02): đã xong. Thêm 11 đặc trưng, tổng cộng 22:
   - Dòng tiền: `value_ratio20`, `value_ratio60`, `avg_value20`.
   - Đột phá: `breakout20`, `breakout250`.
   - Trần/sàn: `limit_up_streak`, `limit_down_streak`.
   - Khoảng trống giá: `gap`.
   - Tuổi niêm yết: `listed_sessions`, tối đa 250.
   - Thị trường: `index_close_ma50`, `breadth_ma20`.

   Chi tiết cách tính:
   - Tỷ lệ dòng tiền so với trung bình các phiên **trước** hôm nay, để đột biến hôm nay không tự kéo mốc so sánh lên.
   - Cửa sổ vượt đỉnh cố định 20 và 250 phiên, nên bỏ tham số `screener.breakout_window`.
   - **Phiên không có giao dịch được điền theo lịch** trước khi tính (giá giữ nguyên, khối lượng 0) và không xuất ra bảng. Nếu không điền, mã chỉ giao dịch 1/5 số phiên sẽ có thanh khoản trung bình bị phóng đại 5 lần.
   - Bảng đặc trưng có thêm cột thông tin `close` (không phải đặc trưng), để bộ lọc kiểm tra giá có vừa vốn không.
   - Test chống rò rỉ chạy với hai mã, có mã thiếu phiên và mã niêm yết muộn. Đã cài thử rò rỉ ở `breadth_ma20` và `value_ratio20`, test đều bắt được.

   Kết quả trên dữ liệu thật:
   - 763.034 dòng, 407 mã, chạy mất 16 giây.
   - Đột biến "giá trị giao dịch ≥ 3 lần và tăng ≥ 4%" xuất hiện ở 1,8% số dòng. Trong đó 4.370 dòng đạt điều kiện an toàn, rải trên 1.558/2.154 ngày.
   - Tỷ lệ nhãn 1 ở các dòng đó là 39,5%, so với 28,9% trên toàn bảng. **Đây mới là tín hiệu sơ bộ.** Nhãn tính từ giá đóng cửa ngày t, trong khi thực tế mua ở giá mở cửa t+1 và phải trừ phí. Kết luận phải chờ backtest ở bước 5.
   - Ví dụ làm giá trong dữ liệu: DAT năm 2020 tăng trần 39 phiên liền với khối lượng 10–1.000 cổ phiếu mỗi phiên, rồi giảm sàn. Bộ lọc thanh khoản loại được kiểu này.
   - Hạn chế: với mã từng ở UPCoM/HNX, chuỗi trần/sàn ở giai đoạn đó dùng ngưỡng 6,5% của HOSE, nên một số phiên tăng mạnh nhưng chưa chạm trần (biên độ ±10–15%) vẫn bị đếm là trần.

4. **Bộ lọc `scan(features, date)`.** Trả về ba danh sách:
   - **Ứng viên mua:** đạt điều kiện an toàn và có ít nhất một cờ đột biến tăng (dòng tiền đột biến kèm giá tăng, hoặc vượt đỉnh N phiên).
   - **Theo dõi:** mã mới niêm yết dưới `min_listed_sessions` phiên, hoặc mã có đột biến nhưng chưa đạt điều kiện an toàn.
   - **Cảnh báo giảm:** giảm sàn, hoặc dòng tiền đột biến kèm giảm mạnh. Nhóm này chỉ dùng để cảnh báo mã bạn đang giữ, không bao giờ thành gợi ý mua.

   Điều kiện an toàn gồm:
   - thanh khoản ≥ `min_avg_value_20d`;
   - giá × `lot_size` ≤ `capital.amount`, trừ khi cho phép lô lẻ;
   - không thuộc diện cảnh báo, kiểm soát, hạn chế hoặc tạm ngừng;
   - đã niêm yết đủ `min_listed_sessions` phiên.

   Trạng thái (2026-11-02): đã xong, `python -m src.screener.scan [--date YYYY-MM-DD]`.
   - Hàm `scan_frame` chạy được trên toàn bộ bảng đặc trưng (0,2 giây cho 763 nghìn dòng), nên backtest dùng chung một logic với gợi ý hằng ngày.
   - Cờ tăng: `value_spike` (giá trị giao dịch ≥ 3 lần TB20 và giá tăng ≥ 4%), `new_high20` (vượt đỉnh 20 phiên, phiên tăng).
   - Cờ phụ: `new_high250`, `limit_up`, dùng để mô tả và để các quy tắc backtest lọc thêm.
   - Cờ giảm: `limit_down`, `value_drop`.
   - Ứng viên mua xếp hạng theo `value_ratio20`. Mỗi mã kèm lý do bằng tiếng Việt (hàm `explain`), dùng lại cho Telegram ở Giai đoạn 4.
   - Mã mới niêm yết chưa có trong bảng đặc trưng, nên được đọc từ giá gốc (hàm `new_listings`).
   - Trên toàn lịch sử: 16.815 dòng ứng viên mua, trung vị 6 mã mỗi ngày, 131/2.154 ngày không có ứng viên. Phần lớn ứng viên đến từ `new_high20` (15.770 dòng); `value_spike` chỉ có 4.370 dòng.
   - Hạn chế: giá quá khứ đã được điều chỉnh theo cổ tức, nên trong backtest điều kiện "vừa vốn" là gần đúng. Mã từng chia cổ tức bằng cổ phiếu sẽ trông rẻ hơn thực tế ở quá khứ.
5. **Backtest giả thuyết đột biến bằng quy tắc, chưa dùng mô hình.**
   - Mở rộng `simulate()`: mỗi ngày chọn tối đa 1 mã từ các ứng viên (xếp hạng theo tỷ lệ giá trị giao dịch), chỉ vào lệnh khi đang không giữ mã nào, vì vốn chỉ đủ cho 1 vị thế.
   - Thử các quy tắc:
     - A: tỷ lệ giá trị giao dịch ≥ 3 và ret_1 ≥ 4%, giữ 5 phiên.
     - B: như A, nhưng chỉ khi VN-Index nằm trên MA50.
     - C: chỉ mua khi vượt đỉnh 20 phiên; bỏ qua mã vừa tăng trần, để tránh mua đuổi.
   - Đo thêm hai chỉ số:
     - tỷ lệ lệnh mà giá mở cửa phiên sau đã tăng hơn 3% so với giá đóng cửa ngày tín hiệu (mua đuổi);
     - số lệnh không thoát được đúng hạn. Giả lập: nếu phiên thoát giảm sàn thì dời sang phiên sau.
   - So sánh với VN-Index mua và giữ, và chạy lại với phí gấp đôi.
6. Ghi `reports/screener_backtest.json` và ghi kết luận vào Nhật ký quyết định.

Điểm quyết định: nếu không quy tắc nào thắng VN-Index mua và giữ sau phí, thì dữ liệu chưa ủng hộ giả thuyết "theo dõi đột biến". Khi đó ghi lại kết luận, rồi thử đổi horizon, ngưỡng hoặc thu hẹp về nhóm mã thanh khoản cao, trước khi sang Giai đoạn 3.

Hoàn thành khi:
- dữ liệu khoảng 400 mã cập nhật hằng ngày, chạy lại báo "+0 dòng";
- test chống rò rỉ đạt với đặc trưng mới;
- `scan` chạy được cho một ngày bất kỳ trong quá khứ;
- có báo cáo backtest các quy tắc.

**Trạng thái (2026-11-02): đã xong.** Chạy bằng `python -m src.backtest.screener`, kết quả ở `reports/screener_backtest.json`.

Cách mô phỏng (`src/backtest/screener.py`):
- Một vị thế, tính bằng tiền thật: vốn 2 triệu, mua theo lô 100 cổ phiếu.
- Mua ở giá mở cửa t+1, giữ 5 phiên, bán ở giá mở cửa.
- Không mua được mã trần cả phiên; không bán được mã sàn cả phiên (dời sang phiên sau).
- Thêm mốc đối chứng: chọn **ngẫu nhiên** một mã đạt điều kiện an toàn, chạy 20 lần.
- Thêm thước đo không phụ thuộc vốn: lợi nhuận trung bình sau mỗi tín hiệu.

Kết quả giai đoạn 2018-03-20 → 2026-11-02:

| | Tổng | MaxDD | Lệnh | Phí x2 | Bỏ 2 lệnh lãi nhất | Mua đuổi |
|---|---|---|---|---|---|---|
| A: GTGD ≥ 3 lần, tăng ≥ 4% | −63,0% | 80,1% | 338 | −90,1% | −88,8% | 24% |
| B: như A, VN-Index trên MA50 | −76,9% | 85,1% | 224 | −85,2% | −93,0% | 20% |
| C: vượt đỉnh 20 phiên, bỏ mã vừa trần | −85,9% | 87,5% | 206 | −86,6% | −93,7% | 1% |
| D: mọi ứng viên của bộ lọc | −86,2% | 91,7% | 377 | −91,2% | −96,3% | 19% |
| Ngẫu nhiên trong nhóm an toàn (trung vị, p10–p90) | −51,1% (−88% → +30%) | 76,6% | 431 | | | |
| VN-Index mua và giữ | +47,6% | 45,3% | | | | |

Chất lượng tín hiệu, giữ 5 phiên, chưa trừ phí (mã xếp hạng 1 mỗi ngày):

| | Mua ở giá mở cửa t+1 (thực tế) | Mua ở giá đóng cửa t (như nhãn) |
|---|---|---|
| Mã an toàn bất kỳ | +0,36% | +0,33% |
| A | **−0,55%** (trung vị −1,15%) | +0,92% |
| B | −0,45% | +1,13% |
| C | +0,06% | +0,17% |
| D | −0,33% | +0,81% |

**Kết luận:**
1. **Dữ liệu không ủng hộ giả thuyết "mua mã đột biến ở phiên sau".**
   - Không quy tắc nào thắng VN-Index, cũng không thắng mốc chọn ngẫu nhiên.
   - Lưới 12 tổ hợp ngưỡng (giá trị giao dịch gấp 2/3/5/8 lần, tăng 2/4/6%) đều cho lợi nhuận âm khi mua ở giá mở cửa t+1 (từ −0,01% đến −0,70%), so với +0,36% của mốc.
   - Kết luận không phụ thuộc vào ngưỡng đã chọn.
2. **Lợi thế có thật nhưng đã nằm hết trong cú nhảy giá qua đêm.**
   - Nếu mua được ở giá đóng cửa ngày đột biến, lợi nhuận 5 phiên là +0,9% đến +2,0%.
   - Nhưng sáng hôm sau giá mở cửa đã cao hơn trung bình 1,1–2,6%, và sau đó giá có xu hướng giảm lại.
   - Đột biến càng mạnh thì kết quả càng tệ.
3. **Phí là lực cản lớn nhất khi giữ 5 phiên.**
   - Với một mã an toàn bất kỳ, lợi nhuận sau một vòng mua bán là −0,04% nếu giữ 5 phiên, +0,32% nếu giữ 10 phiên, +1,06% nếu giữ 20 phiên.
   - Khoảng 50 vòng mua bán mỗi năm, mỗi vòng tốn 0,4%, ăn mất khoảng 20% mỗi năm.
4. **Kết quả theo năm dao động rất mạnh.**
   - Các quy tắc chỉ thắng lớn trong năm 2020–2021, khi thị trường bùng nổ (A: +149% và +102%).
   - Các năm còn lại phần lớn lỗ nặng.
5. **Nhãn hiện tại (đóng cửa t → đóng cửa t+5) gây hiểu sai.** Nó thưởng cho phần nhảy giá qua đêm mà nhà đầu tư không bắt được. Tỷ lệ nhãn 1 ở bước 3 (39,5% so với 28,9%) chính là ảo ảnh này.

Theo điểm quyết định ở trên, chưa sang Giai đoạn 3 cho đến khi chọn hướng đi. Các đề xuất đang chờ quyết định:

| # | Đề xuất | Lý do |
|---|---|---|
| 1 | Đổi nhãn thành lợi nhuận mở cửa t+1 → mở cửa t+1+horizon (khuyến nghị làm trong mọi trường hợp) | Khớp với cách giao dịch thật. Nếu giữ nhãn cũ, mô hình sẽ học cách dự đoán cú nhảy qua đêm và lặp lại đúng lỗi của quy tắc A |
| 2 | Tăng horizon từ 5 lên 10–20 phiên | Giảm số vòng mua bán, nên giảm lực cản của phí. Đây là thay đổi mục tiêu sản phẩm |
| 3 | Bộ lọc chỉ giữ vai trò theo dõi và cảnh báo; cờ đột biến trở thành đặc trưng cho mô hình, không dùng làm quy tắc mua | Bộ lọc vẫn hữu ích để biết thị trường đang có gì, nhưng mua đuổi thì lỗ |
| 4 | Train mô hình trên mọi dòng đạt điều kiện an toàn, không chỉ trên ứng viên của bộ lọc | Ứng viên của bộ lọc kém hơn mốc ngẫu nhiên, nên không có lý do giới hạn tập train vào nhóm này |
| 5 | (Để sau) Mua ở phiên ATC ngày đột biến | Mua ở giá đóng cửa thì lợi nhuận dương. Nhưng cần dữ liệu trong phiên lúc khoảng 14:15 để phát hiện đột biến trước ATC, mà dữ liệu đó ngoài phạm vi hiện tại. Kết quả "đóng → đóng" cũng lạc quan hơn thực tế, vì dùng thông tin của cả phiên |

### Giai đoạn 3: Mô hình và backtest (2–3 tuần)

**Thí nghiệm tổ hợp đề xuất (2026-11-03).** Chạy bằng `python -m src.models.experiment`, kết quả ở `reports/phase3_experiments.json`.

Thiết lập chung:
- Nhãn mới: lợi nhuận mở cửa t+1 → mở cửa t+1+giữ, so với ngưỡng 2%.
- LightGBM walk-forward: train 3 năm, test 6 tháng, trượt 6 tháng, khoảng đệm giữ+1 phiên.
- Đủ 22 đặc trưng. Mỗi ngày mua mã có xác suất cao nhất.
- Mô phỏng một vị thế, vốn 2 triệu, có phí.
- Giai đoạn ngoài mẫu: 2021-03-22 → 2026-11-02.

| Thí nghiệm | Giữ | Train / chọn trong | AUC | Lợi nhuận TB mỗi lệnh (mã top 1) / TB cả tập | Tổng | MaxDD | Phí x2 | Thắng ngẫu nhiên |
|---|---|---|---|---|---|---|---|---|
| 1 | 5 | ứng viên / ứng viên | 0,544 | 0,83% / 0,13% | −47,5% | 84,9% | −90,6% | 70% |
| 1+2 | 10 | ứng viên / ứng viên | 0,532 | 1,48% / 0,93% | +45,2% | 69,4% | −79,6% | 80% |
| 1+2 | 20 | ứng viên / ứng viên | 0,486 | 2,01% / 2,13% | −5,0% | 76,0% | −87,2% | 40% |
| 1+3 | 5 | ứng viên / mọi mã an toàn | 0,550 | 1,00% / 0,29% | −77,2% | 91,6% | −94,3% | 0% |
| 1+4 | 5 | mọi mã an toàn / ứng viên | 0,526 | 0,28% / 0,13% | −88,2% | 93,1% | −91,7% | 0% |
| 1+3+4 | 5 | an toàn / an toàn | 0,540 | 0,28% / 0,29% | −89,4% | 91,1% | −90,6% | 0% |
| 1+2+3+4 | 20 | an toàn / an toàn | 0,534 | 2,12% / 1,15% | +86,5% | 66,3% | +80,3% | 100% |
| Ngẫu nhiên an toàn (trung vị) | 5 / 10 / 20 | | | | −58,0% / +1,5% / +5,6% | | | |
| VN-Index mua và giữ | | | | | +43,2% | 40,3% | | |

Kiểm tra độ bền của thí nghiệm tốt nhất (1+2+3+4, giữ 20 phiên), chỉ đổi seed ngẫu nhiên của LightGBM:

| Seed | 42 (bảng trên) | 1 | 2 | 3 |
|---|---|---|---|---|
| Mua top 1 mỗi ngày | +86,5% | +0,9% | −87,1% | −66,4% |
| Chỉ mua khi xác suất ≥ 0,55 (24–32 lệnh) | +243,7% | +31,7% | −17,3% | +43,7% |

**Kết luận:**
1. **Chưa tổ hợp nào có lợi thế đáng tin.**
   - AUC chỉ 0,49–0,55, tức mô hình gần như không phân biệt được mã sẽ tăng.
   - Thí nghiệm tốt nhất chỉ đổi seed đã dao động từ +86% xuống −87%: đó là may mắn của khoảng 70 lệnh, không phải lợi thế.
   - Không cấu hình nào đạt tiêu chí max drawdown < 15%; tất cả đều 66–93%.
2. **Đề xuất 2 (giữ lâu hơn) có ích rõ nhất,** và đến từ việc giảm phí chứ không phải từ mô hình. Chọn ngẫu nhiên trong nhóm an toàn cho trung vị −58% nếu giữ 5 phiên, nhưng +5,6% nếu giữ 20 phiên.
3. **Đề xuất 3 và 4 không cải thiện khi giữ 5 phiên.** Train hoặc chọn trong mọi mã an toàn không giúp mô hình chọn mã tốt hơn.
4. **Mô hình chủ yếu học tín hiệu của cả thị trường, không phải của từng mã.**
   - Đặc trưng quan trọng nhất là `index_close_ma50` và `breadth_ma20`, chiếm 30–70% tổng mức quan trọng.
   - Trong khi đó, chiến lược mua 1 mã mỗi ngày luôn có tiền trong thị trường, nên không tận dụng được tín hiệu thời điểm.
   - Biến thể "chỉ mua khi xác suất ≥ 0,55" chỉ có tiền trong thị trường khoảng 44% thời gian, và kết quả tốt hơn ở 3/4 seed. Đây là gợi ý nên thử hướng **định thời điểm thị trường**.
**Hướng A – chọn thời điểm thị trường (2026-11-03).** Chạy bằng `python -m src.models.timing`, kết quả ở `reports/timing.json`.

Câu hỏi hệ thống trả lời: "nên có tiền trong thị trường hay đứng ngoài". Khi vào thì mua ETF FUEKIV30 (mô phỏng VN30; một lô 100 khoảng 1,25 triệu; giao dịch khoảng 0,3 tỷ/phiên). VN30 dùng làm đại diện để có lịch sử từ 2018.

Thiết lập:
- 16 đặc trưng toàn thị trường mỗi phiên: xu hướng và biến động của VN-Index; tỷ lệ mã trên MA20/MA50; tỷ lệ mã vượt đỉnh, tăng trần, giảm sàn; dòng tiền chung. Có test chống rò rỉ.
- Mô hình hồi quy logistic walk-forward, thử 2 horizon (10, 20 phiên) × 3 mức C. Báo cáo mọi biến thể.
- So với 5 quy tắc đơn giản và mua giữ. Có phí và thuế như cổ phiếu.

Kết quả, giai đoạn ngoài mẫu 2021-03-22 → 2026-11-02, đo trên VN30:

| | Tổng | MaxDD | Sharpe | Trong thị trường |
|---|---|---|---|---|
| Mua và giữ | +50,7% | 42,5% | 0,46 | 100% |
| Giá > MA200 | +38,3% | 24,8% | 0,46 | 68% |
| MA20 > MA50 | +30,2% | 30,9% | 0,40 | 58% |
| Độ rộng > 50% | +23,2% | **15,6%** | 0,40 | 46% |
| Giá > MA50 / MA100 | +12,8% / +3,3% | 36% | | |
| Logistic (6 biến thể) | từ −18,5% đến +22,0% | 29–42% | | 73–94% |

Toàn giai đoạn 2018–2026 (chỉ quy tắc, không cần train): mua giữ +59,2% (MaxDD 48%); Giá > MA200 +83,1% (MaxDD 25%, Sharpe 0,58); Độ rộng > 50% +41,6% (MaxDD 26%).

Đo trên giá thật của ETF FUEKIV30 (2022-01 → 2026-11): mua giữ +33,0% (MaxDD 42%); MA20 > MA50 +44,5% (MaxDD 25%); Độ rộng > 50% +19,4% (MaxDD 18%). Cùng giai đoạn nhưng đo trên chỉ số VN30 thì MA20 > MA50 lại thua mua giữ (+11,6% so với +18,0%). Thứ hạng không ổn định giữa ETF và chỉ số. ETF tăng nhiều hơn chỉ số vì giá quỹ có tính cổ tức, còn VN30 là chỉ số giá.

**Kết luận hướng A:**
1. **Mô hình logistic không giúp được gì:** cả 6 biến thể đều thua mua giữ, phần lớn còn thua các quy tắc đơn giản. Gợi ý từ thí nghiệm chọn mã ("mô hình học tín hiệu thị trường") không đứng vững khi kiểm chứng riêng.
2. **Quy tắc đơn giản giảm sụt giảm khoảng một nửa nhưng thường đổi lại lợi nhuận thấp hơn.** MaxDD còn 15–31% so với 42–48% của mua giữ. Riêng Giá > MA200 thắng mua giữ ở toàn giai đoạn (+83% so với +59%), nhưng thua ở giai đoạn 2021–2026.
3. **Chưa cách nào đạt cùng lúc hai tiêu chí ở mục 7** (thắng VN-Index và MaxDD < 15%). Gần nhất là Độ rộng > 50%, với MaxDD 15,1–15,6%, nhưng lợi nhuận thấp hơn mua giữ.
4. Với 2 triệu chỉ mua được 1 lô ETF (khoảng 1,25 triệu), nên khoảng 60% vốn được đầu tư. Lợi nhuận thực tế bằng khoảng 0,6 lần các con số trên, trừ khi mua thêm lô lẻ.

5. **Lỗi đã gặp và đã chặn:** lần chạy đầu cho AUC = 1,000 vì cột lợi nhuận tương lai bị lưu trùng tên với đặc trưng `ret_5`/`ret_20`. Đã đổi tên thành `fwd_ret_*`, thêm kiểm tra chặn trùng tên và thêm `tests/test_experiment.py`.

File: `src/models/train.py`, `notebooks/03_model_review.ipynb`.

Công việc:
1. `walk_forward_splits`: train 3 năm, test 6 tháng, trượt 6 tháng. Bỏ `horizon_days` phiên cuối của mỗi tập train (khoảng đệm) để nhãn không chồng lấn sang tập test.
2. Tập train gồm các cặp `(date, symbol)` được `scan` chọn làm ứng viên mua tại chính ngày đó (lọc theo thời điểm). Không train trên toàn bộ mã, cũng không chỉ trên 5 mã ban đầu.
3. Train LightGBM với tham số vừa phải (num_leaves 15–31, learning_rate 0,05, 200–500 cây, early stopping trên phần cuối tập train).
4. Gom dự đoán out-of-sample của mọi fold. Mỗi ngày chọn ứng viên có xác suất cao nhất, với điều kiện xác suất trên `prob_threshold`.
5. Backtest bằng `simulate()` một vị thế của Giai đoạn 2.5.
6. So sánh với **quy tắc tốt nhất của Giai đoạn 2.5** và VN-Index mua và giữ. Xem feature importance, thử 2–3 mức `prob_threshold`, xem kết quả theo từng nhóm (thị trường lên hoặc xuống, mã vốn hoá nhỏ hoặc lớn).
7. Ghi nhận kết quả vào mục Nhật ký quyết định bên dưới.

Điểm quyết định: mô hình phải thắng quy tắc đơn giản sau phí thì mới đáng dùng. Nếu không thắng, dùng quy tắc cho Giai đoạn 4, hoặc quay lại Giai đoạn 2.5 (thêm hoặc bỏ đặc trưng, đổi horizon, đổi ngưỡng) thay vì tăng độ phức tạp mô hình.

Hoàn thành khi: có `models/<version>.pkl` và `reports/<version>_metrics.json`, kết luận rõ thắng hay thua quy tắc đơn giản và baseline.

### Giai đoạn 4: Pipeline và dashboard (khoảng 1–2 tuần)

File: `src/models/predict.py`, `daily_run.py`, `src/notify/telegram.py`, `src/storage/db.py`, `dashboard/app.py`, `scripts/run_daily.ps1`.

Công việc:
1. `predict_today`: nạp mô hình mới nhất, chấm điểm các ứng viên mua của phiên cuối, trả về xác suất, tín hiệu và cờ đột biến. Nếu Giai đoạn 3 chọn dùng quy tắc thì bước này chỉ xếp hạng theo quy tắc.
2. Thêm bảng SQLite:
   - `scans`: kết quả lọc mỗi ngày (mã, nhóm, các cờ đột biến).
   - `holdings`: mã bạn đang giữ thật, nhập tay qua dashboard (mã, ngày mua, giá mua, số lượng).
3. `daily_run.py`:
   - ghi một dòng `runs` trạng thái running;
   - chạy lần lượt: cập nhật danh sách mã (nếu quá `refresh_days`), tải dữ liệu, tạo đặc trưng, lọc, dự đoán, lưu, gửi Telegram;
   - nếu phiên cuối không đổi so với lần chạy trước thì ghi `skipped` và dừng;
   - bọc toàn bộ trong try/except, lỗi thì gửi Telegram báo lỗi;
   - đo thời gian chạy, vì tải khoảng 400 mã có thể mất vài phút.
4. Cập nhật `actual_return` cho các dự đoán đã đủ `horizon_days` phiên.
5. Tin nhắn Telegram mỗi phiên. Ví dụ, với mã giả định:
   ```
   StockAssistant – phiên 2026-11-02 · VN-Index trên MA50
   Gợi ý mua (đặt ở phiên sau):
   1. ABC 18,5 · xác suất 0,62 · GTGD gấp 4,2 lần TB20, vượt đỉnh 20 phiên · 100 cp ≈ 1,85 triệu
   Theo dõi: XYZ (niêm yết 3 phiên, +20% phiên đầu)
   Mã đang giữ: DEF đủ 5 phiên, đến hạn xem xét bán · GHI giảm sàn, GTGD gấp 5 lần
   ```
6. Tạo bot bằng BotFather, điền `TELEGRAM_BOT_TOKEN` và `TELEGRAM_CHAT_ID` vào `.env`.
7. Task Scheduler: trigger hằng tuần thứ Hai đến thứ Sáu 15:30, action `powershell.exe -ExecutionPolicy Bypass -File "D:\Code\StockAssistant\scripts\run_daily.ps1"`, tick "Run whether user is logged on or not".
8. Dashboard:
   - gợi ý hôm nay kèm lý do;
   - danh sách theo dõi và cảnh báo;
   - form nhập và sửa `holdings`;
   - biểu đồ giá có điểm tín hiệu;
   - bảng dự đoán so với thực tế;
   - chỉ số backtest.

Hoàn thành khi: 5 phiên liên tiếp chạy tự động, mỗi phiên có tin nhắn và dòng `runs` thành công.

**Trạng thái (2026-11-03): đã dựng xong, đang chờ 5 phiên chạy tự động.** Nội dung được điều chỉnh theo kết luận nghiên cứu: không gợi ý mua đuổi đột biến; tín hiệu chính là mô hình xếp hạng `model_10` chạy bằng tiền ảo.

- **`daily_run.py`:**
  - chạy lần lượt: danh sách mã (mỗi tuần) → tải giá → đặc trưng → dữ liệu yếu tố → tiền ảo → báo cáo;
  - ghi bảng `runs` với trạng thái `success`, `skipped` hoặc `failed`; khi lỗi thì gửi Telegram;
  - dừng nếu quá 10% số mã tải lỗi.
  - Đã chạy thử từ đầu đến cuối: 6,5 phút.
- **Lịch Task Scheduler "StockAssistant Daily":**
  - chạy thứ Hai đến thứ Sáu lúc 15:30;
  - chạy bù khi máy bật lại nếu lỡ giờ; giới hạn mỗi lần 2 giờ;
  - chỉ chạy khi người dùng đang đăng nhập Windows.
- **Dự đoán hằng ngày:**
  - lưu vào `predictions`: điểm của mọi mã, cột `signal` = 1 cho top 5;
  - `actual_return` được điền khi đủ 10 phiên;
  - từ đó tính **RankIC thực tế** để so với 0,04 lúc kiểm chứng.
- **Báo cáo** (terminal và Telegram, nếu đã điền `.env`):
  - giá trị hai danh mục ảo, trạng thái lớp rủi ro;
  - lệnh đã khớp, mã đang giữ, lệnh cho phiên sau;
  - cảnh báo giảm của bộ lọc cho mã đang giữ;
  - RankIC thực tế.
- **Dashboard `streamlit run dashboard/app.py`** gồm 5 tab:
  - Tiền ảo: giá trị, mã đang giữ, lệnh, lịch sử khớp, RankIC thực tế;
  - Thị trường: VN30 so với MA200, độ rộng thị trường, top mã của mô hình;
  - Bộ lọc: cảnh báo và mã đột biến của 30 phiên gần nhất;
  - Nghiên cứu;
  - Nhật ký chạy.

  Đã kiểm tra bằng `streamlit.testing.AppTest`: không lỗi.

### Giai đoạn 5: Paper trading, rồi vốn thật nhỏ (tối thiểu 3 tháng + 3 tháng)

**Trạng thái (2026-11-03): bắt đầu chạy tiền ảo**, cấu hình chọn từ `docs/RESEARCH_PLAN.md`.

Hai danh mục ảo, mỗi danh mục 10 triệu:
- **`model_10`:** mô hình xếp hạng 10 phiên; giữ 5 mã; xét lại mỗi 10 phiên; giữ lại mã cũ nếu còn trong top 10; chỉ lô chẵn; bán hết và giữ tiền khi VN30 dưới MA200.
- **`etf`:** mua giữ FUEKIV30, làm mốc so sánh.

Cách hoạt động:
- Khớp lệnh theo đúng luật của bộ mô phỏng nghiên cứu: giá mở cửa phiên sau, T+2, không khớp khi trần/sàn cả phiên, phí và thuế. `tests/test_paper.py` khẳng định giá trị danh mục khớp từng phiên với `simulate_topk`.
- Mô hình được train lại mỗi 20 phiên.
- Khi chọn mã, loại thêm mã đang bị cảnh báo, kiểm soát hoặc hạn chế.

Thành phần:
- `src/paper/engine.py`: sổ lệnh ảo.
- `src/paper/live.py`: khởi tạo, xử lý hằng ngày, báo cáo.
- `daily_run.py`: pipeline đầy đủ.
- Trạng thái lưu trong `data/stock.db`, các bảng `paper_state`, `paper_equity`, `paper_fills`.

Khởi tạo ngày 2026-11-02 (dữ liệu đến phiên đó): VN30 đang dưới MA200, nên `model_10` giữ toàn bộ tiền mặt; `etf` mua FUEKIV30 ở phiên 2026-11-03.

Việc cần theo dõi: chênh lệch giữa tiền ảo và mô phỏng cùng kỳ; số lệnh không khớp; hành vi khi lớp rủi ro bật/tắt. Sau ít nhất 3 tháng, so với tiêu chí ở mục 7.

Công việc:
1. Ghi tiêu chí hiệu quả (mục 7) vào mục Nhật ký quyết định trước ngày bắt đầu.
2. Mỗi gợi ý mua số 1 tạo một dòng `paper_trades`, theo đúng quy tắc một vị thế của backtest, và đóng sau `horizon_days` phiên.
3. Cuối tuần: so lợi nhuận paper trading với kết quả backtest cùng kỳ dài tương đương.
4. Đầu tháng: retrain với dữ liệu mới, ghi phiên bản mới, không xoá phiên bản cũ.
5. Khi đạt tiêu chí mục 7: dùng vốn thật tối đa 2 triệu và tự đặt lệnh theo gợi ý. Ghi mỗi lệnh thật vào `holdings`, để so sánh giá khớp thật với giá mở cửa mà backtest giả định.

## 6. Rủi ro và cách xử lý

| Rủi ro | Dấu hiệu | Cách xử lý |
|---|---|---|
| KBS hoặc VCI đổi API, nguồn lỗi | fetch báo lỗi, cột khác | Mỗi nguồn cô lập trong `src/data/sources/`, tự chuyển sang nguồn dự phòng, `probe` để đối chiếu |
| Nguồn chặn khi tải nhiều mã | Lỗi hàng loạt, timeout | Nghỉ giữa các yêu cầu, tải lại riêng các mã lỗi, nguồn dự phòng |
| Rò rỉ dữ liệu tương lai | Backtest đẹp bất thường (Sharpe trên 2) | Test chống rò rỉ, khoảng đệm giữa train và test, bộ lọc theo thời điểm |
| Sai lệch sống sót | Backtest tốt hơn paper trading một cách hệ thống | Ghi rõ hạn chế; bổ sung mã đã huỷ niêm yết nếu tìm được nguồn |
| Overfitting | Kết quả dao động mạnh giữa các fold | Giảm độ phức tạp, ít đặc trưng hơn, nhìn kết quả từng fold |
| Chi phí bị đánh giá thấp | Lợi nhuận biến mất khi tăng phí nhẹ | Chạy lại backtest với phí gấp đôi, kết quả vẫn phải dương |
| Mã bị làm giá | Tăng trần liên tiếp không có tin, dòng tiền đột biến ở mã nhỏ | Thanh khoản tối thiểu, loại mã diện cảnh báo, đặc trưng chuỗi trần để mô hình học, quy tắc C không mua mã vừa tăng trần |
| Kẹt sàn, không bán được | Giảm sàn liên tiếp, không có người mua | Giả lập dời phiên thoát trong backtest, cảnh báo sớm cho mã đang giữ, chỉ giữ 1 vị thế nhỏ |
| Mua đuổi | Giá mở cửa phiên sau đã tăng mạnh so với giá đóng cửa ngày tín hiệu | Đo tỷ lệ này trong backtest; cân nhắc gợi ý giá mua tối đa (lệnh LO) thay vì mua ở giá mở cửa |
| Mã mới niêm yết thiếu lịch sử | Đặc trưng NaN, biến động cực đoan | Chỉ đưa vào danh sách theo dõi cho đến khi đủ `min_listed_sessions` phiên |
| Pipeline chạy lâu | Tin nhắn đến muộn | Đo thời gian, tải song song có giới hạn |
| Máy tắt lúc chạy lịch | Thiếu dòng `runs` | Task Scheduler "Run as soon as possible after a scheduled start is missed" |

## 7. Tiêu chí trước khi dùng vốn thật

Phải đạt cả bốn tiêu chí trong paper trading mới dùng vốn thật (tối đa 2 triệu):

1. Paper trading đủ 3 tháng trở lên.
2. Thắng mua và giữ VN-Index sau phí trong cùng kỳ.
3. Max drawdown dưới 15%.
4. Bỏ 2 lệnh lãi lớn nhất, kết quả vẫn dương.

Sau ít nhất 3 tháng dùng vốn thật mà kết quả vẫn giữ được bốn tiêu chí trên, mới tính đến tăng vốn, thêm sàn HNX/UPCoM hoặc tự động hoá.

## 8. Nhật ký quyết định

Ghi mỗi quyết định quan trọng một dòng để sau này biết vì sao hệ thống như hiện tại.

| Ngày | Quyết định | Lý do | Kết quả |
|---|---|---|---|
| | Khởi tạo dự án với 5 mã, horizon 5 phiên, ngưỡng 2% | Thanh khoản cao, phù hợp T+2 | |
| 2026-10-16 | Nguồn chính KBS, dự phòng VCI | Hai nguồn khớp giá đóng cửa (lệch ≤ 0,031%), KBS khớp khối lượng VN-Index không gồm thoả thuận | Đã xác minh bằng probe |
| 2026-10-16 | Giữ nguyên dữ liệu gốc; làm sạch OHLC và không điền phiên 2018-01-24 ở bước tạo đặc trưng | 11 lỗi nhỏ từ nguồn, ảnh hưởng không đáng kể | Áp dụng ở Giai đoạn 2 |
| 2026-10-17 | MACD histogram chia cho giá đóng cửa | Giá giữa các mã chênh nhau hơn 10 lần, mô hình train chung cần đặc trưng không phụ thuộc mức giá | Áp dụng trong `add_indicators` |
| 2026-10-17 | Backtest: vào/ra ở giá mở cửa phiên sau tín hiệu, giữ tối thiểu 2 phiên, dồn toàn bộ vốn một mã, đóng vị thế còn mở ở giá đóng cửa phiên cuối | Đơn giản, sát thực tế T+2; VN-Index mua và giữ không phí làm mốc | Baseline 2018-01 → 2026-10: VN-Index +70,6% (MaxDD 45%). MA20/50 chỉ hơn mua và giữ ở MaxDD, thua về tổng lợi nhuận ở 4/5 mã. Chi tiết `reports/baseline.json` |
| 2026-11-02 | Hệ thống chỉ gợi ý, không đặt lệnh; vốn thật ban đầu tối đa 2 triệu, đặt lệnh tay | Kiểm chứng bằng tiền thật nhỏ trước khi nghĩ đến tự động hoá | |
| 2026-11-02 | Mở rộng từ 5 mã lên toàn HOSE với bộ lọc dòng tiền và giá đột biến (Giai đoạn 2.5) | 5 mã lớn ít biến động; với 2 triệu không mua được 100 cổ phiếu của mã nào trong 5 mã (giá 2026-10-16: HPG 2,09 triệu, các mã còn lại 5,7–7,4 triệu) | |
| 2026-11-02 | Mã mới niêm yết chỉ theo dõi; mã giảm mạnh chỉ dùng để cảnh báo, không gợi ý mua | Mã mới thiếu lịch sử và biến động cực đoan; không bán khống được | |
| 2026-11-02 | Kiểm chứng giả thuyết đột biến bằng quy tắc đơn giản trước khi train mô hình | Mô hình phải thắng quy tắc đơn giản mới đáng dùng | |
| 2026-11-02 | Danh sách mã và trạng thái giao dịch lấy từ VCI; giá vẫn lấy từ KBS, dự phòng VCI | KBS chưa tìm thấy endpoint danh sách mã; VCI có trạng thái cảnh báo, kiểm soát, hạn chế | 408 mã HOSE, xem Giai đoạn 2.5 |
| 2026-11-02 | Chưa đưa mã đã huỷ niêm yết vào backtest | VCI có 237 mã đã huỷ niêm yết và vẫn còn lịch sử giá, nhưng không cho biết sàn cũ | Sai lệch sống sót ghi nhận là hạn chế; xem lại nếu suy ra được sàn cũ |
| 2026-11-02 | Tải toàn bộ lịch sử bằng một yêu cầu thay vì từng năm | Đã đối chiếu FPT, HPG, VN-Index: khớp 100% với dữ liệu tải từng năm | Tải 400 mã nhanh khoảng 9 lần |
| 2026-11-02 | Tự tải lại toàn bộ lịch sử của mã khi giá chồng lấn lệch quá 1% | Với khoảng 400 mã, không thể chạy `--full` tay sau mỗi lần chia cổ tức hoặc tách | Áp dụng trong `update_symbol` |
| 2026-11-02 | Điền phiên không có giao dịch theo lịch giao dịch trước khi tính đặc trưng; thay quyết định 2026-10-16 về việc không điền phiên | Với 400 mã, khoảng 10% số mã thiếu trên 20% số phiên; nếu không điền, thanh khoản và cửa sổ N phiên bị sai | Phiên được điền không xuất ra bảng, chỉ dùng để tính |
| 2026-11-02 | Backtest bộ lọc: một vị thế tính bằng tiền thật (vốn 2 triệu, lô 100), mua/bán ở giá mở cửa, không khớp được khi trần/sàn cả phiên, có mốc chọn ngẫu nhiên trong nhóm an toàn | Sát với cách bạn sẽ giao dịch; mốc ngẫu nhiên tách được tác dụng của cờ đột biến khỏi tác dụng của việc chọn mã rẻ, đủ thanh khoản | `src/backtest/screener.py` |
| 2026-11-02 | Kết luận Giai đoạn 2.5: giả thuyết "mua mã đột biến ở phiên sau" không được dữ liệu ủng hộ | Cả 4 quy tắc thua VN-Index (+47,6%) và thua mốc ngẫu nhiên; lợi thế nằm hết trong cú nhảy giá qua đêm (+1,1–2,6%); kết luận giữ nguyên trên lưới 12 tổ hợp ngưỡng | A −63%, B −77%, C −86%, D −86%. Đề xuất hướng tiếp theo ở cuối Giai đoạn 2.5, chờ quyết định |
| 2026-11-03 | Đổi nhãn thành lợi nhuận mở cửa t+1 → mở cửa t+1+horizon (đề xuất 1) | Nhãn cũ thưởng cho phần nhảy giá qua đêm không bắt được | Áp dụng trong `add_label`; tỷ lệ nhãn 1 là 29,9% |
| 2026-11-03 | Thí nghiệm tổ hợp 1+2, 1+3, 1+4 (thêm 1+3+4 và 1+2+3+4) | Người dùng yêu cầu so sánh trước khi chọn hướng | Chưa tổ hợp nào có lợi thế bền (AUC ≤ 0,55; tốt nhất +86% nhưng đổi seed thì −87% đến +1%). Giữ lâu hơn giảm phí rõ rệt. Mô hình chủ yếu học tín hiệu thị trường chung |
| 2026-11-03 | Thử hướng A: chọn thời điểm thị trường, phương tiện là ETF FUEKIV30, nhãn là VN30 tăng sau 10/20 phiên | Người dùng chọn hướng A | Logistic không thắng mua giữ (6/6 biến thể). Quy tắc đơn giản giảm MaxDD còn khoảng một nửa nhưng thường lãi ít hơn. Chưa cách nào đạt cả hai tiêu chí ở mục 7 |
| 2026-11-03 | Nghiên cứu R1–R4 theo cách của Qlib/Alphalens/Numerai, ghi riêng trong `docs/RESEARCH_PLAN.md` | Người dùng yêu cầu thử từng hướng và các tổ hợp | Mô hình xếp hạng `model_10` có RankIC ngoài mẫu khoảng 0,04, dương mọi năm. Danh mục nhiều mã chưa thắng VN30 một cách đáng tin (DSR ≤ 0,46 sau khoảng 300 lần thử; mất lợi thế khi trượt giá lô lẻ 0,5%; thắng chủ yếu nhờ 2021–2022) |
