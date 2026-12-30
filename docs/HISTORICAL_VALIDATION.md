# Kiểm định lịch sử HOSE

Chạy tại thư mục gốc sau khi cài các phụ thuộc của dự án.

```shell
python -m src.research.validation --data data --cutoff 2026-10-30
streamlit run dashboard/app.py
```

Thư mục dữ liệu cần có universe.parquet, raw/ (gồm VNINDEX và VN30), raw_former/, flows/ và fundamentals/. Nếu hai thư mục cuối nằm riêng, thêm `--extra đường_dẫn_thư_mục_cha`. Không cần điểm số tính trước. Mỗi lần chạy tạo thư mục mới trong reports/validation/. Để xem lại một lần chạy, đặt thư mục chứa validation.json và các CSV ngay dưới reports/validation/. Tab Nghiên cứu hiển thị kết quả. Việc chạy kiểm định không thay đổi sổ tiền ảo, mô hình đang dùng hoặc gửi thông báo.

## Cách đọc

- Mỗi mã được xét theo quý đã kết thúc gần nhất có đủ bằng chứng về sàn theo quy tắc trong src/data/former.py. Không lấp thông tin bằng nhãn quý tương lai. Mã ở cả hai nguồn dùng giá trong raw/. Chưa có hồ sơ niêm yết chính thức theo ngày. Quy tắc có thể bỏ sót mã mới, gán sai sàn hoặc phản ứng chậm khi chuyển sàn.
- Lọc từ 60 phiên và giá trị giao dịch trung bình 20 phiên từ 1 tỷ đồng. Đặc trưng dòng tiền gồm mua ròng nước ngoài 20 phiên và chênh lệch lệnh 5 phiên, trễ một phiên giao dịch. Kỳ 20 và 60 thêm E/P, SUE và thay đổi lợi nhuận so với cùng kỳ trên vốn chủ. Được dùng từ ngày sau công bố, có thể có ngày công bố ước tính và số liệu được điều chỉnh lại. Thiếu dữ liệu được gán hạng trung tính sau chuẩn hóa.
- Dự báo thứ hạng lợi nhuận mở cửa t+1 đến mở cửa t+1+h. Cửa sổ huấn luyện ba năm, cách ly h+1 phiên, đánh giá từng sáu tháng. LightGBM và LambdaRank lấy trung bình điểm hai seed. LambdaRank huấn luyện cho k=5 ở cả hai mức vốn. Ensemble trung bình hạng ba mô hình Ridge, LightGBM và LambdaRank. Legacy là R2 gốc huấn luyện lại ở h=10 trên cùng tập mã, không thêm dòng tiền. Random là một đối chứng ngẫu nhiên cố định.
- Mọi kỳ dự báo đều xét lại danh mục mỗi 10 phiên và khi VN30 trở lại trên MA200. Mỗi vị thế có ngân sách cơ sở bằng NAV chia số mã tối đa. Vị thế cũ trong top 2k được giữ. Biến thể opt phân bổ phần vốn còn lại cho vị thế mới bằng hiệp phương sai co rút 60 phiên, lợi nhuận vượt trung bình theo nhóm điểm đã đáo hạn và chi phí giao dịch. Khi chưa đủ dữ liệu dùng phân bổ cơ sở.
- Khớp lô 100 tại mở cửa phiên sau. Tham số phí, thuế, độ trễ và trượt giá được lưu trong validation.json. Khối lượng mở cửa ước tính bằng 1% bình quân 20 phiên trước, bằng 0 nếu phiên không giao dịch. Giá điều chỉnh được dùng để tính cả số lô. Không tách riêng cổ tức và chia tách. Giữ giá cuối nếu thiếu báo giá nên có thể đánh giá cao vị thế không bán được. Kiểm tra stale_marks, blocked_sells và fills.csv trước khi diễn giải.
- nav.csv bắt đầu bằng 1. annual.csv gồm cả năm đầu và cuối không đủ 12 tháng. metrics.csv chứa mức giảm tối đa theo độ lớn dương, tỷ lệ trên thang 0–1, Sharpe năm hóa và số lần bán. above và below ghép lãi theo trạng thái VN30 so với MA200 phiên trước. excess_t là thống kê HAC với độ trễ 59 phiên cho chênh lệch lợi nhuận ngày so với VN30. ic_t dùng độ trễ h−1. dsr_run chỉ hiệu chỉnh cho các chiến lược của lần chạy, có tương quan lẫn nhau. Không diễn giải như xác suất sinh lời.
- stress.csv mô phỏng lại R2, LightGBM và ensemble kỳ 10 khi trượt giá mỗi chiều gấp đôi. Chi phí cao hơn có thể làm thay đổi số lô, danh mục và cả chuỗi lợi nhuận. Các chỉ số giá tham chiếu không tính chi phí giao dịch.
- Giữ riêng dữ liệu sau ngày khóa. Việc chọn cấu hình tốt nhất sau khi xem kết quả có thể gây quá khớp. Cần chốt trước tiêu chí và chạy kiểm chứng độc lập trước khi thay đổi mô hình tiền ảo.
