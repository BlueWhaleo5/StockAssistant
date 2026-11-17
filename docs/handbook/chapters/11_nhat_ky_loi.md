# Chương 11. Nhật ký lỗi và bài học

Chương này gom mọi lỗi thật và mọi "cám dỗ" đã gặp trong dự án vào một chỗ, để ôn nhanh và để làm danh sách kiểm tra cho dự án sau. Cột cuối chỉ chương có phân tích chi tiết.

## 11.1 Bảng tổng hợp

| # | Nơi xảy ra | Triệu chứng | Nguyên nhân gốc | Cách sửa và phòng ngừa | Chương |
|---|---|---|---|---|---|
| 1 | Dữ liệu | Không cài được `vnstock` | Thư viện bị PyPI cách ly từ 24/09/2026 | Tự viết `src/data/sources/` sau một giao diện chung; nguồn dự phòng; `requirements.lock` | 4 |
| 2 | Dữ liệu | Mã ít giao dịch trông có thanh khoản cao | KBS không trả ngày không giao dịch; trung bình tính trên dòng thay vì phiên | `fill_sessions` điền phiên theo lịch, khối lượng 0 | 4 |
| 3 | Dữ liệu | `high/low` không bao `open/close` ở 298 mã | Lỗi nhỏ từ nguồn | `clean_ohlc`; kiểm tra an toàn chỉ chặn lỗi hàng loạt | 4 |
| 4 | Dữ liệu | Giá quá khứ đổi sau khi chia cổ tức | Nguồn điều chỉnh lại lịch sử | So phần chồng lấn; lệch > 1% thì tải lại toàn bộ | 2 |
| 5 | Cấu hình | Ngưỡng thanh khoản là chuỗi | PyYAML: `1.0e9` không phải số theo YAML 1.1 | Viết số nguyên; test kiểu dữ liệu của cấu hình | 4 |
| 6 | Đặc trưng | Cờ bộ lọc đè lên đặc trưng | Hai khái niệm dùng chung một tên | Đổi thành `new_high20`, `new_high250` | 6 |
| 7 | Nhãn | Tín hiệu đột biến trông rất mạnh (39,5% so với 28,9%) | Nhãn "đóng → đóng" thưởng cú nhảy giá qua đêm | Nhãn "mở cửa t+1 → mở cửa t+1+h" | 6 |
| 8 | Mô hình | AUC = 1,000 | Lợi nhuận tương lai lưu tên `ret_5`/`ret_20`, đè đặc trưng | Tiền tố `fwd_ret_*`; chặn trùng tên; test | 6 |
| 9 | Mô hình | Đổi seed: +86% → −87% | Danh mục 1 mã, khoảng 70 lệnh: may rủi lấn át | Trung bình nhiều seed; báo mọi seed; danh mục nhiều mã | 7 |
| 10 | Nghiên cứu | Muốn chọn `low_vol` vì tốt ngoài mẫu | Chọn sau khi nhìn | Tiêu chí viết trước; kiểm tra lại trên dữ liệu mới | 5 |
| 11 | Nghiên cứu | R = 5 lãi nhất khi vốn 10 triệu | Một lần thử nữa trên dữ liệu đã nhìn | Giữ họ cấu hình đã khai báo; dùng danh mục bóng | 9 |
| 12 | Mô phỏng | So sánh khoá sàn khi thiếu giá tham chiếu | So sánh với NaN/None không cho kết quả đúng | Kiểm tra rõ "có giá tham chiếu không"; test trường hợp biên | 2 |
| 13 | Kiểm thử | Test không bắt lỗi ở phiên đặc biệt | Dữ liệu giả quá "sạch" | Dữ liệu giả có trần/sàn khoá, khối lượng 0, phiên mất | 7 |
| 14 | Thư viện | Cảnh báo `eval_set` của LightGBM | API thay đổi giữa các phiên bản | `eval_X`/`eval_y`; khoá phiên bản | 8 |
| 15 | Dashboard | Cảnh báo `use_container_width` | Streamlit đổi API | `width="stretch"` | 10 |
| 16 | Vận hành | Lần chạy bù buổi sáng không làm gì | Dữ liệu phiên chưa chốt trước 15:00 | `data_ready_hour`; ghi `skipped`. Hành vi đúng | 2 |
| 17 | Vận hành | Hàng chục dòng `divide by zero in log` | log(0) ở mã bị đình chỉ | `where(> 0)`; chứng minh dữ liệu giống hệt | 10 |
| 18 | Vận hành | Log giả lẫn vào log thật | Test ghi cùng file log | `LOG_FILE` + `tests/conftest.py` | 10 |
| 19 | Bảo mật | Quy tắc kiểm tra mới chặn nhầm 299/411 file | Ngưỡng đặt theo trực giác | Hiệu chỉnh trên dữ liệu thật trước khi bật | 4 |
| 20 | Bảo mật | Nạp pickle có thể chạy mã lạ | Định dạng pickle | Mã băm SHA-256 đi kèm; sai thì train lại | 10 |
| 21 | Nghiên cứu | RankIC tăng nhưng lợi nhuận danh mục giảm (P1, P2b) | RankIC đo cả tập mã; danh mục chỉ mua dùng đầu bảng | Đo thêm lợi nhuận vượt trội của top 5 và top 20% | 14 |
| 22 | Nghiên cứu | Cùng cấu hình, kết quả từ +59% đến +187% | Mỗi lần train lại với seed khác cho một mô hình khác | Chạy nhiều nhóm seed, báo phân phối, so theo cặp | 14 |
| 23 | Nghiên cứu | Yếu tố tốt (`ep`, t = 4,1) làm mô hình tệ hơn | Giả thuyết: đặc trưng đổi chậm bị dùng như "chứng minh thư" của từng mã. Chuẩn hoá thành thứ hạng không giúp | Kết hợp tuyến tính hoặc mô hình riêng cho khoảng giữ dài | 14 |
| 24 | Nghiên cứu | Khối ngoại mua ròng ngược chiều trong mẫu rồi biến mất ngoài mẫu | Quy tắc chọn "t ≥ 2 trong mẫu" chọn cả nhiễu | Tiêu chí viết trước; luôn kiểm tra ngoài mẫu | 14 |
| 25 | Mô phỏng | Mã được mua nhờ ràng buộc ngành bị bán ngay lần sau | Vùng đệm tính trên bảng xếp hạng gốc | Tính vùng đệm trên bảng đã áp ràng buộc; test | 14 |
| 26 | Dữ liệu | Bốn mã khối ngoại bị loại vì tỉ lệ sở hữu âm | Vài phiên lỗi lẻ tẻ năm 2018 | Bỏ giá trị của phiên lỗi, chỉ loại mã khi quá 1% số phiên lỗi | 14 |
| 27 | Dữ liệu | 2,4% số quý UPCoM bị nhận nhầm là HOSE | Suy sàn chỉ từ biên độ; mã ít biến động không lộ ra | Thêm dấu hiệu bước giá 100 đồng; đo sai số trên mã đã biết sàn | 14 |
| 28 | Hạ tầng | Cài MLflow có thể đổi phiên bản thư viện của pipeline thật | Một môi trường cho mọi việc | Môi trường riêng ghim theo lock; dấu vân tay trước và sau | 15 |
| 29 | Hạ tầng | `import mlflow` thành công dù chưa cài | Thư mục dữ liệu trùng tên thư viện | Đổi tên thành `mlflow-data`; kiểm tra thuộc tính của gói | 15 |
| 30 | Hạ tầng | Bật DAG sau 15:30 chạy ngay một lần | Airflow chạy bù khung giờ gần nhất dù `catchup=False` | Tạo DAG ở trạng thái tạm dừng; ghi vào quy trình chuyển đổi | 15 |

## 11.2 Mười tám bài học lớn

1. **Kết quả tốt bất thường là triệu chứng của lỗi** cho đến khi chứng minh ngược lại (AUC = 1,000; tương quan −0,536 của đặc trưng rò rỉ).
2. **Đo ở mức giá bạn thật sự khớp được.** Lợi thế của mã đột biến nằm hết trong cú nhảy qua đêm.
3. **Chi phí × vòng quay quyết định chiến lược sống hay chết.** 0,4% mỗi vòng × 50 vòng = 20% mỗi năm.
4. **Đặt câu hỏi xếp hạng thay vì "tăng hay giảm".** Đó là bước ngoặt cho tín hiệu dương đầu tiên đứng vững.
5. **Chỉ tin ngoài mẫu, và viết tiêu chí trước khi nhìn.** Chọn sau khi nhìn là tự lừa mình.
6. **Đếm số lần thử.** Deflated Sharpe 0,99 với 1 lần thử, 0,37 với 270 lần, trên cùng một chuỗi lợi nhuận.
7. **Luôn có mốc ngẫu nhiên.** Danh mục ngẫu nhiên cùng cấu hình dao động từ −27% đến +50%.
8. **Một mã là xổ số.** Các con số lớn nhất đều đến từ k = 1, và đều không đáng tin.
9. **Đơn giản trước, phức tạp sau.** Quy tắc MA200 một dòng bền hơn mô hình logistic 16 đặc trưng.
10. **Hai cài đặt độc lập khớp nhau là bằng chứng mạnh** (sổ lệnh ảo và bộ mô phỏng, sai số 10<sup>−12</sup>).
11. **Mọi quy tắc mới, kể cả quy tắc an toàn, phải thử trên dữ liệu thật trước khi bật.**
12. **Thiết kế chiến lược theo vốn thật.** Cùng một tín hiệu: +4,8% với 2 triệu, +147% với 10 triệu.
13. **Với danh mục chỉ mua, đo đầu trên của bảng xếp hạng.** RankIC của cả tập mã có thể tăng khi lợi nhuận danh mục giảm.
14. **Kết quả của một chiến lược là một phân phối.** Cùng cấu hình cho +59% đến +187%; so sánh theo cặp trên cùng mô hình.
15. **Tiêu chí viết trước và kết quả âm là phát hiện.** Bốn hướng mở rộng không đạt, và quy trình đủ chặt để không nới tiêu chí sau khi nhìn.
16. **Yếu tố tốt riêng lẻ chưa chắc làm mô hình tốt hơn.** Cách đưa vào mô hình quan trọng ngang với yếu tố.
17. **Cách ly khi thay đổi hệ thống đang chạy.** Môi trường riêng, bản sao dữ liệu, gắn chỉ đọc, dấu vân tay trước và sau.
18. **Mặc định tắt cho mọi thứ tự động mới.** DAG tạm dừng, theo dõi thí nghiệm không làm gì khi không có thư viện, chỉ một nơi chạy pipeline.

## 11.3 Danh sách kiểm tra cho dự án tiếp theo

Trước khi tin một kết quả, đánh dấu từng mục:

- ☐ Nhãn khớp với giá thật sự khớp được (mở cửa phiên sau, hoặc giá bạn chứng minh được).
- ☐ Mọi đặc trưng qua phép thử cắt dữ liệu; đã cố ý cài rò rỉ để chứng minh phép thử hoạt động.
- ☐ Không cột nào ở tương lai trùng tên hoặc giống tên cột quá khứ.
- ☐ Walk-forward có khoảng đệm ≥ độ dài nhãn + 1.
- ☐ Chi phí, thuế, trượt giá, T+2, trần/sàn, lô đều có trong mô phỏng.
- ☐ Có mốc mua giữ **và** mốc ngẫu nhiên cùng cấu hình.
- ☐ Tiêu chí chọn và tiêu chí "hiệu quả" được viết trước khi chạy.
- ☐ Đã đếm số lần thử và tính Deflated Sharpe.
- ☐ Đã xem kết quả từng năm, đổi seed, tăng chi phí, bỏ vài lệnh tốt nhất.
- ☐ Đã ghi rõ những giả định còn lạc quan và sai lệch còn tồn tại (ví dụ sai lệch sống sót).
- ☐ Có kế hoạch tiền ảo với tiêu chí đánh giá viết trước.
- ☐ Với chiến lược chỉ mua: đã đo lợi nhuận vượt trội của top k và top 20%, không chỉ RankIC.
- ☐ So sánh hai cấu hình bằng cách chạy nhiều nhóm seed và so theo cặp, không bằng hai con số rời.
- ☐ Mọi thay đổi trên hệ thống đang chạy có môi trường riêng, bản sao dữ liệu và bằng chứng (dấu vân tay) rằng đường chạy thật không đổi.

:::bai-tap
**Bài 11.1.** Chọn 3 lỗi trong bảng mà bạn nghĩ mình dễ mắc nhất. Với mỗi lỗi, viết một test tự động có thể bắt được nó trong dự án tiếp theo.

**Bài 11.2.** Lỗi số 2 (thiếu phiên) và lỗi số 7 (nhãn đóng → đóng) đều làm một tín hiệu trông tốt hơn thực tế. Tìm thêm một cơ chế khác trong dữ liệu chứng khoán Việt Nam có thể làm điều tương tự.
:::
