# Chương 10. Tiền ảo, vận hành và bảo mật

Một chiến lược tốt trên giấy vẫn có thể thất bại vì những lý do rất đời thường: máy tắt lúc 15:30, nguồn dữ liệu chậm, mô hình train lại sai, token bị lộ, cơ sở dữ liệu hỏng. Chương này nói về phần "kỹ sư" của nghề định lượng: chạy mỗi ngày, đo mỗi ngày, và không để hệ thống tự làm hại mình.

## 10.1 Vì sao cần tiền ảo sau backtest

Backtest trả lời "quy tắc này đã làm gì trong quá khứ". Tiền ảo trả lời hai câu hỏi khác:

1. **Hệ thống có làm đúng điều backtest giả định không?** Dữ liệu có về đúng giờ không, mô hình có train lại đúng không, lệnh có được ra đúng lúc không. Phần chênh giữa kết quả mô phỏng và kết quả thực hiện gọi là **chi phí thực thi (implementation shortfall)**.
2. **Lợi thế có còn trên dữ liệu chưa ai nhìn thấy không?** Sau khoảng 300 lần thử, mọi kết quả backtest đều mang "nợ" đa kiểm định. Dữ liệu mới là cách duy nhất để trả món nợ đó.

## 10.2 Sổ lệnh ảo

`src/paper/engine.py` cài đặt lớp `Book` với ba thao tác, gọi theo đúng trình tự thời gian thật:

| Thao tác | Khi nào | Làm gì |
|---|---|---|
| `fill(date, quotes, costs)` | Phiên t+1, giá mở cửa | Khớp lệnh bán rồi lệnh mua đã quyết định hôm trước, theo đúng luật của `simulate_topk` |
| `mark(date, closes)` | Sau phiên, giá đóng cửa | Định giá danh mục, lưu `paper_equity` |
| `decide(ranked, in_market)` | Sau phiên t | Từ xếp hạng mới và lớp rủi ro, quyết định bán gì, mua gì cho phiên sau |

Trạng thái (tiền, mã đang giữ, lệnh chờ) được lưu thành JSON trong bảng `paper_state` sau mỗi lần chạy, nên máy tắt giữa chừng cũng không mất sổ.

:::du-an
`tests/test_paper.py` chạy `Book` từng phiên trên dữ liệu giả có trần/sàn khoá, phiên không giao dịch và phiên bị mất, **lưu rồi nạp lại trạng thái giữa chừng**, và khẳng định giá trị danh mục khớp với `simulate_topk` ở mọi phiên, sai số 10<sup>−12</sup>. Nhờ test này, kết quả tiền ảo có thể so trực tiếp với kết quả nghiên cứu: mọi chênh lệch đến từ dữ liệu mới, không phải từ khác biệt cài đặt.
:::

## 10.3 Hai danh mục và những gì được ghi lại

| Danh mục | Cấu hình | Vai trò |
|---|---|---|
| `model_10` | Mô hình xếp hạng 10 phiên; k = 5; xét lại mỗi 10 phiên; đệm 2; chỉ lô chẵn; lớp rủi ro VN30 > MA200 | Danh mục chính |
| `etf` | Mua giữ FUEKIV30 | Mốc so sánh trên cùng dữ liệu, cùng luật khớp |

Mỗi danh mục bắt đầu với 10 triệu ảo. Cơ sở dữ liệu ghi lại:
- `paper_equity`: giá trị, tiền mặt, số mã, trạng thái lớp rủi ro mỗi phiên;
- `paper_fills`: mọi lệnh đã khớp, kèm phí;
- `predictions`: điểm của **mọi mã** mỗi ngày, cột `signal = 1` cho top 5, và lợi nhuận thật khi đủ 10 phiên.

Trạng thái ngày 06/11/2026 (Bài 10.1):

| Danh mục | Giá trị | Thay đổi | Ghi chú |
|---|---|---|---|
| `etf` | 10.322.875 đ | +3,23% | Mua 700 FUEKIV30 giá 12.500 đ ngày 03/11 (8,75 triệu, phí 13.125 đ); tiền mặt còn 1.236.875 đ vì phải mua tròn lô |
| `model_10` | 10.000.000 đ | 0% | 100% tiền mặt: VN30 dưới MA200 |

## 10.4 Lộ trình đánh giá

| Mốc | Kiểm tra |
|---|---|
| 5 phiên đầu | Pipeline chạy đủ, không lỗi, mỗi phiên một dòng `runs` thành công |
| Khoảng 2 tuần | Có RankIC thực tế đầu tiên (cần 10 phiên để biết lợi nhuận thật) |
| Mỗi tuần | So tiền ảo với mô phỏng cùng kỳ; đếm lệnh không khớp; xem hành vi khi lớp rủi ro bật/tắt |
| Tối thiểu 3 tháng | So với tiêu chí trước khi dùng tiền thật |

**Tiêu chí trước khi dùng tiền thật** (mục 7 của `docs/PLAN.md`, viết trước khi chạy): đủ 3 tháng; thắng mua giữ VN-Index sau phí cùng kỳ; MaxDD dưới 15%; bỏ 2 lệnh lãi lớn nhất vẫn dương. Nghiên cứu bổ sung thêm: trượt giá lô lẻ thật ≤ 0,2% và tiền ảo theo kịp mô phỏng.

:::luu-y
**Nếu VN30 ở dưới MA200 suốt 3 tháng,** `model_10` sẽ không giao dịch lệnh nào, và phép so sánh lợi nhuận không nói được gì. May là dự án vẫn lưu điểm của mọi mã **mỗi ngày**, bất kể lớp rủi ro. RankIC thực tế vẫn đo được chất lượng xếp hạng ngay cả khi danh mục đứng ngoài. Hãy viết trước cách đánh giá cho tình huống này (Bài 10.2).
:::

## 10.5 Pipeline hằng ngày

`daily_run.py` chạy lần lượt, mỗi bước đọc và ghi file cố định nên có thể chạy lại từng bước:

1. Kiểm tra không có lần chạy khác đang chạy; tính cảnh báo sức khoẻ.
2. Cập nhật danh sách mã (mỗi 7 ngày).
3. Tải giá khoảng 411 mã. Quá 10% số mã lỗi thì dừng.
4. Tạo đặc trưng và dữ liệu nghiên cứu.
5. Xử lý tiền ảo: khớp lệnh, định giá, train lại nếu đến hạn, chấm điểm, quyết định, lưu dự đoán.
6. Gửi báo cáo; ghi `runs` là `success`, `skipped` hoặc `failed`; sao lưu nếu thành công.

| Ngày | Bắt đầu | Trạng thái | Thời gian | Ghi chú |
|---|---|---|---|---|
| 03/11 | 10:29 | skipped | 387 giây | Chạy bù khi bật máy; phiên chưa chốt (trước 15:00) |
| 03/11 | 15:30 | success | 457 giây | Phiên đầu, ETF khớp lệnh mua |
| 04/11 | 17:38 | success | 331 giây | Bắt đầu muộn hơn lịch 15:30 |
| 05/11 | 15:30 | success | 533 giây | |
| 06/11 | 15:30 | success | 971 giây | Nguồn chậm: riêng tải dữ liệu 909 giây, so với 304–506 giây các ngày trước |
| 09/11 | 15:30 | success | 369 giây | |
| 10/11 | 15:50 | success | 388 giây | Bắt đầu muộn 20 phút so với lịch |
| 11/11 | 16:17 | success | 378 giây | Bắt đầu muộn 47 phút |
| 12/11 | 15:30 | success | 391 giây | |
| 13/11 | 15:30 | success | 399 giây | |
| 16/11 | 15:30 | success | 832 giây | |
| 17/11 | 15:30 | success | 550 giây | |

:::du-an
Lịch Task Scheduler "StockAssistant Daily": thứ Hai đến thứ Sáu lúc 15:30; nếu lỡ giờ (máy tắt) thì chạy bù khi máy bật; giới hạn 2 giờ mỗi lần; chỉ chạy khi người dùng đang đăng nhập Windows. Script gọi là `scripts/run_daily.ps1`.
:::

## 10.6 Độ tin cậy: log, cảnh báo, sao lưu, khoá

| Cơ chế | Cài đặt | Chống lại |
|---|---|---|
| Log xoay vòng | `logs/app.log`, 5 file × 1 MB; test ghi riêng `logs/test.log` | Mất dấu vết; log giả lẫn log thật |
| Bảng `runs` | Mỗi lần chạy một dòng, có thời gian và thông điệp | Không biết hôm nào chạy, hôm nào không |
| Cảnh báo sức khoẻ | ≥ 2 lần lỗi liên tiếp; > 2 ngày làm việc không có lần thành công | Hệ thống "chết lặng" nhiều ngày |
| Telegram | Báo cáo mỗi phiên, báo lỗi ngay khi pipeline lỗi (cần điền token trong `.env`; thử bằng `python -m src.notify.telegram`) | Lỗi không ai biết |
| Sao lưu | API backup của SQLite, kiểm tra `integrity_check` trước, giữ 30 bản trong `data/backups/` | Hỏng hoặc mất cơ sở dữ liệu |
| Khoá chạy trùng | Có lần chạy `running` trong 3 giờ gần nhất thì bỏ qua | Lịch tự động và chạy tay ghi đè lẫn nhau |

:::loi Cảnh báo "divide by zero" trong terminal
**Triệu chứng.** Terminal của phiên chạy 06/11 in hàng chục dòng `RuntimeWarning: divide by zero encountered in log`.

**Nguyên nhân gốc.** Yếu tố `liquidity` = log(giá trị giao dịch TB 20 phiên). Với mã bị đình chỉ 20 phiên liền, giá trị này bằng 0 và log(0) = −∞. Bước sau đã đổi vô cực thành NaN, và các mã đó cũng bị bộ lọc thanh khoản loại, nên **dữ liệu không sai**. Cảnh báo có ở mọi lần chạy vì mỗi lần đều tính lại toàn bộ lịch sử.

**Cách sửa.** Tính log chỉ khi giá trị > 0: `np.log(avg_value.where(avg_value > 0))`. Kiểm chứng bằng cách tạo lại dữ liệu nghiên cứu với chế độ coi mọi cảnh báo là lỗi (`-W error::RuntimeWarning`): không còn cảnh báo, và bảng kết quả **giống hệt từng ô** với bản cũ.

**Bài học.** Cảnh báo vô hại nhưng lặp lại sẽ làm bạn quen mắt và bỏ qua cảnh báo thật. Sửa tận gốc, và chứng minh bản sửa không đổi kết quả.
:::

:::loi Log của test lẫn vào log thật
Chạy `pytest` ghi các dòng giả (mã `XYZ`, "FPT lệch 10%") vào `logs/app.log`, dễ khiến người đọc tưởng có sự cố. Cách sửa: tên file log đọc từ biến môi trường `LOG_FILE` (mặc định `app.log`), và `tests/conftest.py` đặt `LOG_FILE=test.log` trước khi nạp module.
:::

## 10.7 Bảo mật cho một công cụ cá nhân

Công cụ không mở ra Internet, nhưng **mỗi ngày nó tải dữ liệu từ Internet về máy của bạn**. Mô hình mối đe doạ hợp lý:

| Mối đe doạ | Ví dụ | Biện pháp trong dự án |
|---|---|---|
| Nguồn dữ liệu bị chiếm hoặc giả mạo | Trả về file độc hại, chuyển hướng sang máy chủ lạ | Chỉ HTTPS tới 2 máy chủ trong danh sách cho phép; kiểm chứng chỉ TLS; không đi theo chuyển hướng; chỉ nhận JSON; giới hạn 50 MB |
| Dữ liệu giả làm sai giao dịch | Giá âm, ngày ở tương lai, `high/low` vô lý hàng loạt | `_sanity` từ chối và chuyển sang nguồn dự phòng (ngưỡng đã hiệu chỉnh, Chương 4) |
| Ghi file ra ngoài thư mục dữ liệu | Mã chứng khoán kiểu `../x` dùng làm tên file | Mã phải khớp `^[A-Z0-9]{2,12}$` |
| File mô hình bị thay | Pickle chạy được mã tuỳ ý khi nạp | Kèm mã băm SHA-256; không khớp thì không nạp, train lại |
| Lộ bí mật | Token Telegram trong log hoặc trên GitHub | `.env` chỉ tài khoản Windows của bạn đọc được; che token trong log; `.env` trong `.gitignore` |
| Truy cập dashboard từ mạng | Người cùng Wi-Fi mở dashboard | Streamlit chỉ nghe ở `127.0.0.1`, bật chống XSRF, tắt gửi thống kê |
| Chuỗi cung ứng thư viện | Thư viện bị gỡ, đổi hành vi hoặc bị cài mã độc | Ít phụ thuộc; `requirements.lock` ghi đúng phiên bản đã kiểm chứng |
| Mất dữ liệu | Ổ đĩa lỗi, ghi đè nhầm | Sao lưu hằng ngày có kiểm tra toàn vẹn |

:::bai-hoc
Bảo mật tốt cho công cụ cá nhân không cần phức tạp. Ba câu hỏi đủ dùng: **dữ liệu từ ngoài vào có thể làm gì máy mình?** (chặn ở cửa), **file trên đĩa có thể bị thay không?** (kiểm mã băm), **bí mật nằm ở đâu?** (một chỗ, khoá quyền, không vào log). Và như mọi thay đổi khác, kiểm tra an toàn phải được thử trên dữ liệu thật trước khi bật.
:::

## 10.8 Thông báo, báo cáo tuần và danh mục bóng

Ba bổ sung vận hành từ 11/2026, chi tiết kỹ thuật ở mục 15.7:

- **Thông báo đa kênh.** Thay vì chỉ Telegram (cần tạo bot), hệ thống gửi qua mọi kênh được điền trong `.env`: email, ntfy, Teams, Slack, Discord, WhatsApp, Telegram. Kênh lỗi không làm hỏng pipeline hay kênh khác.
- **Báo cáo tuần** khi một tuần khép lại: lợi nhuận từng danh mục, RankIC thực tế kèm t-stat, độ lệch dữ liệu đầu vào (PSI), các lần chạy trễ hoặc lỗi.
- **Danh mục bóng thứ ba, `model_10_r5`** (R = 5), chạy song song từ 02/11 bằng đúng bảng xếp hạng đã lưu. Nó không vào tin nhắn hằng ngày; chỉ so sánh trong báo cáo tuần.

:::du-an
Ba danh mục hiện nay: `model_10` (chính), `etf` (mốc mua giữ), `model_10_r5` (bóng). Lớp rủi ro VN30 > MA200 đang đóng, nên cả `model_10` và `model_10_r5` giữ 100% tiền mặt từ đầu; chỉ `etf` biến động. Điều này nghĩa là sau 12 phiên, phép thử chưa kiểm được khả năng chọn mã qua lợi nhuận, và chỉ RankIC thực tế (được tính độc lập với lớp rủi ro) mới có số liệu. Số RankIC thực tế đầu tiên, +0,065 cho dự đoán ngày 02/11 trên 194 mã, chỉ là **một quan sát** nên chưa kết luận được gì.
:::

## 10.9 Bài tập chương 10

:::bai-tap
**Bài 10.1 [code].** Chạy `bt10_tien_ao.py` mỗi thứ Sáu và ghi lại kết quả. Sau 4 tuần, so lợi nhuận `etf` với lợi nhuận FUEKIV30 tính trực tiếp từ `data/raw/FUEKIV30.parquet`. Chênh lệch đến từ đâu?

**Bài 10.2.** Viết trước kế hoạch đánh giá cho tình huống VN30 ở dưới MA200 suốt 3 tháng: chỉ số nào, ngưỡng nào, và quyết định nào tương ứng với từng kết quả.

**Bài 10.3.** Viết một test cho `health_warnings` trong `daily_run.py`: 3 lần chạy lỗi liên tiếp thì cảnh báo phải chứa "3 lần". Đặt test trong `tests/test_safety.py` và chạy `pytest -q`.

**Bài 10.4.** Bổ sung mô hình mối đe doạ: nêu thêm 3 rủi ro (gợi ý: ổ đĩa đầy, đồng hồ máy sai múi giờ, tài khoản Windows bị chiếm) và biện pháp cho từng rủi ro.

**Bài 10.5.** Giải thích vì sao nạp một file pickle lạ là nguy hiểm. Mã băm SHA-256 đi kèm bảo vệ được trường hợp nào, và **không** bảo vệ được trường hợp nào?
:::
