# Lời nói đầu

Tài liệu này được viết cho một người vừa tự tay xây một hệ thống gợi ý cổ phiếu và muốn hiểu thật sâu mình đang làm gì. Nó có ba mục đích:

1. **Học kiến thức nền** của một trader định lượng: thị trường, thống kê, dữ liệu, yếu tố, backtest, machine learning, xây danh mục, vận hành.
2. **Gắn từng kiến thức với dự án StockAssistant**: khái niệm nằm ở file nào, được dùng ra sao, đã sai ở đâu và sửa thế nào.
3. **Đủ hành trang cho dự án tiếp theo và cho phỏng vấn**: có bài tập chạy trên dữ liệu thật, danh sách dự án mở rộng và một chương riêng về phỏng vấn.

Mọi con số về dự án trong tài liệu đều lấy từ kết quả thật: `docs/PLAN.md`, `docs/RESEARCH_PLAN.md`, `reports/research/*.json` và các script bài tập chạy ngày 06/11/2026; riêng Chương 14, 15 và hai bài tập mới (`bt11`, `bt12`) dùng kết quả đến ngày 17/11/2026. Không có con số minh hoạ nào được bịa ra. Khi dữ liệu được cập nhật, kết quả chạy lại có thể lệch nhẹ ở chữ số cuối.

## Cách đọc tài liệu

- **Đọc theo thứ tự** nếu bạn mới bắt đầu. Mỗi chương dùng khái niệm của chương trước.
- **Mở code song song.** Mỗi chương có hộp "Ứng dụng trong dự án" chỉ ra file và hàm cụ thể. Đọc code ngay lúc đó hiệu quả hơn đọc lý thuyết rồi quên.
- **Làm bài tập trước khi xem lời giải.** Lời giải và kết quả tham khảo nằm ở Phụ lục A.
- **Chương 11 (Nhật ký lỗi) và Chương 13 (Phỏng vấn)** có thể đọc riêng khi cần ôn nhanh.
- **Nếu hướng tới vị trí kỹ sư dữ liệu hoặc ML:** đọc thêm Chương 4, 10 và đặc biệt Chương 15 (CI, SQL, Docker, Airflow, MLflow).

Các hộp ghi chú dùng thống nhất trong tài liệu:

:::du-an
Khái niệm được dùng ở đâu trong StockAssistant, kèm đường dẫn file.
:::

:::loi
Một lỗi thật đã xảy ra trong dự án: triệu chứng, nguyên nhân gốc, cách sửa, cách phòng ngừa.
:::

:::bai-hoc
Điều rút ra, áp dụng được cho mọi dự án định lượng.
:::

:::bai-tap
Bài tập. Bài có ký hiệu **[code]** có script lời giải chạy được trong `docs/handbook/exercises/`.
:::

:::phong-van
Cách một câu hỏi phỏng vấn thường được đặt ra quanh khái niệm vừa học.
:::

## Chạy bài tập

Mọi script bài tập chạy từ thư mục gốc dự án bằng môi trường ảo của dự án, không cần cài thêm gì:

```powershell
cd D:\Code\StockAssistant
.venv\Scripts\python.exe docs\handbook\exercises\bt05_danh_gia_yeu_to.py low_vol 20
```

Các script chỉ đọc dữ liệu, không ghi gì vào `data/` hay cơ sở dữ liệu, nên chạy lúc nào cũng an toàn, kể cả khi lịch chạy hằng ngày đang hoạt động.

## Trạng thái dự án khi soạn tài liệu

| Hạng mục | Trạng thái ngày 17/11/2026 |
|---|---|
| Dữ liệu | 411 mã (408 cổ phiếu HOSE, VN-Index, VN30, ETF FUEKIV30), từ 2018 |
| Nghiên cứu | Xong R1–R4 và giai đoạn 2.0 (P1, P2, P3, P7). Tín hiệu đứng vững duy nhất vẫn là `model_10`, RankIC ngoài mẫu khoảng 0,04; cả bốn hướng mở rộng đều không đạt tiêu chí viết trước (Chương 14) |
| Tiền ảo | Bắt đầu 02/11/2026, vốn 10 triệu mỗi danh mục: `model_10` (đang giữ tiền mặt vì VN30 dưới MA200), `etf` (mua giữ FUEKIV30) và `model_10_r5` (danh mục bóng, chỉ để so sánh). 12 phiên đã xử lý, cấu hình đứng yên |
| Vận hành | Task Scheduler chạy 15:30 thứ Hai đến thứ Sáu (đường chạy thật); thông báo đa kênh, báo cáo tuần, sao lưu, khoá chạy trùng, cảnh báo sức khoẻ. Đã xây và thử trên bản sao: Docker, Airflow, MLflow (đang tắt, Chương 15) |
| Kiểm thử | 222 test tự động đạt (2 test cần MLflow chỉ chạy trong môi trường riêng); `ruff` và `mypy` sạch; CI cấu hình sẵn |

## Lộ trình học gợi ý (12 tuần, song song với 3 tháng chạy tiền ảo)

| Tuần | Nội dung | Việc làm kèm |
|---|---|---|
| 1 | Chương 1–2: tổng quan, thị trường Việt Nam | Đối chiếu luật khớp lệnh trong `src/paper/engine.py` với luật thật |
| 2 | Chương 3: lợi nhuận, rủi ro, thống kê | Bài 3.x, tự tính Sharpe và MaxDD của VN30 |
| 3 | Chương 4: dữ liệu | Đọc `src/data/`, chạy `python -m src.data.quality --verbose` |
| 4–5 | Chương 5–6: yếu tố, nhãn, rò rỉ | Bài 5.x, 6.x; thử một yếu tố tự nghĩ ra |
| 6 | Chương 7: backtest | Đọc `src/research/portfolio.py` từng dòng |
| 7–8 | Chương 8: machine learning | Bài 8.x, tự train một fold |
| 9 | Chương 9: danh mục và rủi ro | Bài 9.x, chạy lại lưới tham số |
| 10 | Chương 10: tiền ảo, vận hành, bảo mật | So kết quả tiền ảo với mô phỏng cùng kỳ |
| 11 | Chương 11–12 và 14: lỗi, bài học, dự án mở rộng, giai đoạn 2.0 | Chọn một hướng chưa làm (P4, P5, P6, P8, P9) và viết kế hoạch với tiêu chí đặt trước; làm bài 14.x |
| 12 | Chương 13 và 15: phỏng vấn, kỹ thuật hệ thống | Tập kể dự án trong 2 phút và 10 phút; đọc `src/pipeline/steps.py` cạnh `daily_run.py`; chạy `bt12` |
