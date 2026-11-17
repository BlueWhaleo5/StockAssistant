# Chương 4. Dữ liệu: nền móng của mọi thứ

"Rác vào, rác ra" đúng gấp đôi trong định lượng, vì rác trong dữ liệu thường **trông giống tín hiệu**. Một mã thiếu phiên trông như có thanh khoản cao; một lần chia cổ tức không được điều chỉnh trông như một cú sập; một trạng thái hôm nay dùng cho quá khứ trông như khả năng né mã xấu. Chương này đi qua từng loại rác đã gặp trong dự án.

## 4.1 Các loại dữ liệu

| Loại | Ví dụ | Dùng để | Trong dự án |
|---|---|---|---|
| Giá ngày (OHLCV) | Mở, cao, thấp, đóng cửa, khối lượng | Đặc trưng kỹ thuật, nhãn, mô phỏng | **Có**, từ 2018, 411 mã |
| Danh sách niêm yết, trạng thái | Sàn, cảnh báo, kiểm soát, tạm ngừng | Chọn tập mã, loại mã xấu | **Có**, chỉ ảnh chụp hiện tại |
| Dữ liệu trong phiên | Lệnh khớp từng phút, sổ lệnh | Chiến lược ATC, đo trượt giá | Chưa |
| Cơ bản | Doanh thu, lợi nhuận, vốn chủ sở hữu, nợ | Yếu tố giá trị (P/E, P/B), chất lượng (ROE) | Chưa |
| Vốn hoá theo thời gian | Số cổ phiếu lưu hành mỗi ngày | Trọng số vốn hoá, bám VN30 đúng cách | Chưa |
| Dòng tiền theo nhóm | Khối ngoại, tự doanh mua/bán ròng | Yếu tố dòng tiền thông minh | Đã thử (P1, Chương 14): không giúp danh mục chỉ mua |
| Văn bản | Tin tức, công bố thông tin | Bộ lọc rủi ro bằng LLM | Chưa (P5) |

Với nhà đầu tư cá nhân, giá ngày là điểm bắt đầu hợp lý: rẻ, đủ dài, ít lỗi thời điểm. Nhưng nó cũng là dữ liệu **mọi người đều có**, nên lợi thế từ nó nhỏ. Các yếu tố mạnh hơn thường cần dữ liệu khó lấy hơn.

## 4.2 Nguồn dữ liệu và rủi ro nhà cung cấp

:::loi Thư viện dữ liệu biến mất khỏi PyPI
**Triệu chứng.** Kế hoạch ban đầu dùng thư viện `vnstock`. Từ 24/09/2026 thư viện này bị PyPI cách ly (quarantine), không cài được nữa.

**Cách xử lý.** Tự viết tầng nguồn dữ liệu trong `src/data/sources/`: mỗi nguồn (KBS, VCI) một file riêng, cùng trả về một DataFrame chuẩn qua `get_daily()`. Nguồn chính lỗi thì tự chuyển sang nguồn dự phòng.

**Bài học.** Phụ thuộc bên ngoài là rủi ro vận hành. Với phần quan trọng nhất (dữ liệu), hãy giữ một giao diện chung do bạn kiểm soát, để đổi nguồn mà không phải sửa phần còn lại của hệ thống. Ghi lại phiên bản thư viện đang chạy ổn (`requirements.lock`).
:::

Khi chọn nguồn, dự án đối chiếu hai nguồn trên cùng dữ liệu trước khi tin: giá đóng cửa KBS và VCI lệch nhau tối đa 0,031%. KBS được chọn làm nguồn chính vì khớp lịch sử VN-Index tốt hơn (khối lượng chỉ số không gồm giao dịch thoả thuận).

Những quyết định kỹ thuật nhỏ nhưng đáng giá:
- **Nghỉ giữa các yêu cầu** (`market.request_pause: 0.2` giây) để không bị nguồn chặn.
- **Tải toàn bộ lịch sử bằng một yêu cầu** thay vì từng năm, sau khi đối chiếu khớp 100% trên FPT, HPG, VN-Index: nhanh khoảng 9 lần.
- **Mã lỗi thì ghi log và chạy tiếp.** Pipeline chỉ dừng khi quá 10% số mã lỗi (`MAX_FAILED_SHARE` trong `daily_run.py`), vì khi đó dữ liệu thiếu quá nhiều để giao dịch.

## 4.3 Chất lượng dữ liệu: những gì đã tìm thấy

`python -m src.data.quality` kiểm tra mọi mã: ngày trùng, giá ≤ 0, `high < low`, biến động vượt biên độ, khoảng trống trên 7 ngày lịch. Kết quả trên dữ liệu thật:

| Vấn đề | Quy mô | Nguyên nhân | Cách xử lý |
|---|---|---|---|
| Thiếu phiên so với lịch VN-Index | Trung vị 0,4%; 47/409 mã thiếu trên 20% | KBS không trả về ngày không có giao dịch | Điền phiên (mục 4.4); bộ lọc thanh khoản loại các mã này |
| `high/low` không bao `open/close` | 298 mã, tối đa khoảng 1,2% số phiên mỗi mã | Lỗi nhỏ từ nguồn | `clean_ohlc` nới `high/low` để bao `open/close` |
| Biến động vượt ±7% | 87 mã, chủ yếu 2018–2022 | Mã từng ở UPCoM/HNX | Ghi nhận là hạn chế |
| Phiên 23/01/2018 | 40 mã có, VN-Index không có | Lỗi lịch của nguồn | Bỏ qua |

:::bai-hoc
**Kiểm tra dữ liệu phải hiệu chỉnh trên dữ liệu thật.** Khi gia cố bảo mật, một quy tắc "từ chối mọi file có phiên `high/low` mâu thuẫn" nghe rất hợp lý, nhưng chạy thử trên 411 file thì **299 file bị chặn nhầm**. Quy tắc cuối cùng chỉ từ chối khi có ít nhất 3 phiên mâu thuẫn **và** trên 5% số phiên, tức mức lỗi hàng loạt chứ không phải lác đác. Luôn chạy quy tắc mới trên toàn bộ dữ liệu hiện có trước khi bật.
:::

## 4.4 Điền phiên: vì sao một mã ít giao dịch trông như sôi động

KBS chỉ trả về những ngày mã có khớp lệnh. Nếu tính "giá trị giao dịch trung bình 20 phiên" trên 20 **dòng** gần nhất, với một mã chỉ giao dịch 1/3 số phiên, 20 dòng đó trải trên khoảng 60 phiên thật, và con số trung bình bỏ qua mọi phiên có giá trị bằng 0.

Ví dụ thật (Bài 4.2): mã DTT chỉ có 8/20 phiên gần nhất có giao dịch.

| Cách tính | Giá trị giao dịch TB 20 phiên |
|---|---|
| Trên 20 dòng có giao dịch (sai) | khoảng 6 triệu đồng/phiên |
| Trên 20 phiên theo lịch, phiên không giao dịch = 0 (đúng) | khoảng 2 triệu đồng/phiên |

Sai gấp 3 lần. Với ngưỡng thanh khoản 1 tỷ đồng, sai số kiểu này có thể đưa một mã gần như không mua bán được vào danh mục.

:::du-an
`fill_sessions` trong `src/features/build.py`:
- điền mọi phiên trong lịch, từ phiên đầu đến phiên cuối của mã;
- phiên được điền có giá = giá đóng cửa phiên trước, khối lượng = 0, cột `traded = False`;
- lịch là **hợp** của lịch VN-Index và ngày của chính mã, nên không mất phiên khi lịch chỉ số thiếu ngày;
- phiên được điền chỉ dùng để **tính**, không xuất ra bảng đặc trưng.
:::

## 4.5 Đúng thời điểm (point-in-time) và sai lệch sống sót

**Đúng thời điểm:** giá trị gắn với ngày t phải là giá trị *đã biết* vào ngày t. Vi phạm phổ biến:
- dùng **trạng thái hôm nay** (cảnh báo, kiểm soát) để lọc mã trong quá khứ;
- gắn báo cáo tài chính theo **ngày kết thúc quý** thay vì **ngày công bố** (thường muộn 20–90 ngày);
- dùng dữ liệu đã được **sửa lại** sau này;
- dùng **thành phần chỉ số hiện tại** cho quá khứ.

**Sai lệch sống sót (survivorship bias):** tập mã trong backtest chỉ gồm những mã *còn sống đến hôm nay*. Các mã đã huỷ niêm yết, thường là mã làm ăn kém, biến mất khỏi dữ liệu. Backtest vì thế **lạc quan hơn sự thật**.

:::du-an
- Tập mã nghiên cứu ở ngày t chỉ dùng dữ liệu đến hết ngày t: thanh khoản 20 phiên trước và số phiên đã giao dịch.
- Trạng thái giao dịch chỉ dùng cho gợi ý hằng ngày, không dùng trong backtest.
- **Hạn chế đã biết:** danh sách mã lấy từ HOSE hiện tại. VCI có 237 mã đã huỷ niêm yết còn lịch sử giá nhưng không cho biết sàn cũ, nên ban đầu chưa đưa vào. Sai lệch này sau đó đã được đo ở P3 (Chương 14): thêm 219 mã từng ở HOSE (suy ra sàn từ biên độ giá và bước giá) gần như không đổi kết quả của `model_10`, dù sai lệch có thật ở cấp tập mã. Tiền ảo vẫn là bằng chứng quan trọng nhất.
:::

## 4.6 Lưu trữ và cập nhật

| Lớp | Định dạng | Lý do |
|---|---|---|
| Dữ liệu gốc | `data/raw/<MÃ>.parquet`, mỗi mã một file | Cập nhật từng mã độc lập; Parquet có kiểu dữ liệu, nén tốt, đọc nhanh |
| Danh sách mã | `data/universe.parquet`, kèm ngày chụp | Chụp lại mỗi 7 ngày; giữ ảnh cũ nếu ảnh mới ít hơn 80% số mã |
| Đặc trưng | `data/processed/features.parquet`, dạng dài `(date, symbol, …)` | Một bảng cho mọi mã, dễ lọc theo ngày |
| Dữ liệu nghiên cứu | `data/processed/research.parquet` | Đặc trưng + yếu tố + lợi nhuận tương lai của tập mã đủ thanh khoản |
| Trạng thái hệ thống | `data/stock.db` (SQLite) | Ghi có giao dịch (transaction): lần chạy, dự đoán, sổ lệnh ảo |

Cập nhật hằng ngày theo kiểu **tăng dần**: chỉ tải 10 ngày gần nhất, ghép với dữ liệu cũ, bỏ trùng theo ngày và giữ bản mới. Chạy lại lần hai phải báo "+0 phiên". Đó là phép thử đơn giản nhất cho tính đúng của việc ghép.

## 4.7 Cấu hình cũng là dữ liệu

Mọi con số nghiệp vụ nằm trong `config/settings.yaml`, không viết cứng trong code. Nhưng YAML có những cái bẫy khó thấy:

:::loi Ngưỡng thanh khoản bị đọc thành chuỗi
**Triệu chứng.** Viết `min_avg_value_20d: 1.0e9` trong YAML, code so sánh `avg_value20 >= ngưỡng` bị lỗi kiểu dữ liệu.

**Nguyên nhân gốc.** PyYAML theo chuẩn YAML 1.1: số mũ phải có dấu (`1.0e+9`). `1.0e9` và `1e9` bị đọc thành **chuỗi**.

**Cách sửa.** Viết số nguyên `1000000000` và thêm test kiểm tra kiểu của các ngưỡng trong `tests/test_config.py`.
:::

Kết quả thật của PyYAML (dùng trong Bài 4.5):

| Viết trong YAML | Python nhận được |
|---|---|
| `1e9`, `1.0e9` | chuỗi `'1e9'`, `'1.0e9'` |
| `1.0e+9` | số thực `1000000000.0` |
| `no`, `on` | `False`, `True` |
| `2018-01-01` (không nháy) | kiểu `date` |
| `"2018-01-01"` | chuỗi |
| `012` | số **10** (hệ bát phân) |

## 4.8 Bài tập chương 4

:::bai-tap
**Bài 4.1.** Giả sử bạn thêm dữ liệu báo cáo tài chính quý để tính P/E. Liệt kê ít nhất 4 cách có thể vô tình nhìn trước tương lai, và cách tránh từng cách.

**Bài 4.2 [code].** Chạy `bt04_phien_thieu.py`. Sửa script để đếm, trong 60 phiên gần nhất, bao nhiêu mã có trên một nửa số phiên không giao dịch. Các mã này có lọt qua bộ lọc thanh khoản 1 tỷ đồng không?

**Bài 4.3.** Thí nghiệm tư duy: nếu thêm 237 mã đã huỷ niêm yết vào dữ liệu, kết quả của **danh mục ngẫu nhiên** sẽ thay đổi theo hướng nào? Còn danh mục `model_10`, vốn chọn mã có độ biến động thấp và quán tính tốt? (Đáp án thực nghiệm ở mục 14.3.)

**Bài 4.4.** Đọc hàm `_sanity` trong `src/data/sources/__init__.py`. Mỗi kiểm tra chặn được loại lỗi nào của nguồn, hoặc loại dữ liệu giả mạo nào? Vì sao không chặn ngay khi có 1 phiên `high/low` mâu thuẫn?

**Bài 4.5.** Không chạy code, đoán PyYAML đọc các giá trị sau thành gì: `1e9`, `0.15`, `yes`, `2026-11-06`, `"0123"`, `0123`. Sau đó kiểm tra bằng `yaml.safe_load`.
:::
