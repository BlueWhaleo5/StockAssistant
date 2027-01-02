# Kiểm định StockAssistant sau khi chọn mô hình

Chạy từ thư mục gốc với Python 3.12 và các thư viện trong dự án. Lần thực nghiệm dùng pandas 2.2.3, LightGBM 4.7.0, scikit-learn 1.8.0, NumPy 2.3.5 và PyArrow 25.0.1. Dùng đúng bộ dữ liệu đã đóng băng và kết quả kiểm định lịch sử cùng phiên bản. Xem [cấu trúc dữ liệu](HISTORICAL_VALIDATION.md).

```shell
python -m src.research.robustness --data data --validation reports/validation/HOSE_20261030 --output reports/robustness/run01 --workers 2
streamlit run dashboard/app.py
```

Thư mục đầu ra phải mới để giữ nguyên lần chạy trước. Để xem kết quả đã chạy, đặt thư mục chứa complete.json và các tệp CSV ngay dưới reports/robustness/. Tab Nghiên cứu chỉ đọc kết quả. Tiến trình không sửa sổ paper, gửi thông báo hay đặt lệnh.

### Chạy lại khi bị gián đoạn

Dùng tên đầu ra mới và giữ nguyên `--cache` (mặc định `reports/.h10-cache`). Mỗi kỳ LightGBM H10 đã hoàn thành được lưu riêng dưới dạng Parquet. Chương trình kiểm tra mã nguồn, đặc trưng, nhãn, phiên bản thư viện, khóa ngày–mã và tổng kiểm tra trước khi tái sử dụng. Nếu tệp bị hỏng, kỳ đó sẽ được chạy lại. Các bước tạo dữ liệu, huấn luyện H60 và mô phỏng vẫn chạy lại. Không đưa thư mục bộ nhớ đệm lên GitHub.

## Sáu phép kiểm tra

1. **Thay đổi từng bước ở H10**. bridge.csv nối năm cấu hình. Đầu tiên dùng danh sách cuối kỳ, loại trạng thái unknown, một seed và không có hai biến dòng tiền bổ sung. Với mã đồng thời có trong hose_membership.parquet, chỉ cho phép chọn trong các khoảng ngày của tệp này như lần chạy gốc. Sau đó dời mốc dữ liệu đầu tiên tới 02/04/2018 để khớp các cửa sổ huấn luyện. Tiếp theo dùng tập mã suy từ các quý đã kết thúc, có cả mã rời sàn. Bước này cũng thay đổi độ rộng thị trường, thứ hạng đặc trưng, nhãn và số mẫu. Cuối cùng thêm cả hai biến rồi lấy trung bình điểm seed 1 và 2. change là chênh lệch lợi nhuận tích lũy theo thứ tự trên. Cửa sổ đầu dài hơn các cửa sổ sau. Không diễn giải các chênh lệch thành quan hệ nhân quả độc lập.
2. **Độ nhạy LightGBM H10**. ablation.csv có 10 seed đơn cho mô hình đầy đủ, trung bình điểm 2 hoặc 10 seed và ba đối chứng ở seed 1, 2. no_net bỏ mua ròng nước ngoài, no_orders bỏ chênh lệch lệnh, no_flow bỏ cả hai. Các biến giá và khối lượng sẵn có vẫn giữ nguyên. Việc bỏ cột có thể thay đổi cách cây lấy mẫu đặc trưng. signals.csv tính tương quan hạng mỗi ngày và tỷ lệ trùng mã đầu bảng trước khi xét trạng thái thị trường, lô và chi phí. top_mean chỉ tính khi biết nhãn.
3. **Quá khớp**. Dùng NAV ngoài mẫu của lần kiểm định trước và loại hai chỉ số cùng các đường ngẫu nhiên lặp lại. pbo.csv đo tỷ lệ chiến lược dẫn đầu Sharpe trong nửa số khối rơi xuống nửa dưới ở các khối còn lại. Chia 8, 10, 12 khối liên tiếp, xét mọi cách chia đôi. Đây là chẩn đoán lựa chọn trên chiến lược có sẵn. Các cách chia phụ thuộc nhau và không đại diện cho mọi lần thử trong quá khứ. bootstrap.csv lấy mẫu lại 2.000 lần theo khối vòng dài 20 hoặc 60 phiên. Dùng cùng chỉ số phiên cho tất cả mô hình. lo, hi là phân vị 2,5% và 97,5% của chênh lệch lợi nhuận trung bình ngày so với VN30. joint_lo, joint_hi dùng phân vị 95% của sai lệch tuyệt đối lớn nhất trên 42 cấu hình.
4. **Trạng thái thị trường**. regime.csv dùng thông tin cuối phiên trước. Ưu tiên trạng thái biến động cao khi độ lệch chuẩn 20 phiên năm hóa từ 25%. Ở những ngày còn lại, MA50 cao hơn MA200 trên 3% là tăng, thấp hơn trên 3% là giảm, còn lại là đi ngang. total ghép lãi các ngày thuộc cùng trạng thái. Đây là phân tích sau mô phỏng, điều kiện giao dịch vẫn là VN30 trên MA200.
5. **Phân bổ vốn**. allocation.csv dùng dự báo H60 trong giai đoạn phát triển. So sánh chia đều với ngân sách tỷ lệ nghịch độ biến động 60 phiên cho vị thế mới. Chỉ xét mã có ít nhất 30 quan sát, độ biến động năm tối thiểu 10%. Một mã nhắm mức biến động 25%, nhiều mã giới hạn 30% NAV mỗi lệnh mới. Dự phòng 3% cho biến động qua đêm, cộng từng lô 100 theo mức giảm sai lệch bình phương lớn nhất so với ngân sách mục tiêu. Có thể giữ tiền mặt. Đây là thuật toán tham lam, giá khớp thực tế trong mô phỏng vẫn dùng phiên sau. Kiểm tra hai mức trượt giá 0,1% và 0,2% mỗi chiều.
6. **Giai đoạn cuối năm**. config/holdout.json đã khóa hai mô hình trước khi chấm. Tập huấn luyện kết thúc khi nhãn H60 đã đáo hạn vào 30/10/2026. Không dùng biến thể phân bổ mới. Bắt đầu từ tiền mặt, ra quyết định đầu tiên sau đóng cửa 30/10. Mô phỏng tới ngày chung cuối có dữ liệu, muộn nhất 31/12. holdout_gate.csv ghi điều kiện vào thị trường cuối từng ngày cho phiên kế tiếp. holdout.csv chỉ đánh giá đạt nếu có ít nhất 60 phiên, 10 vị thế đã đóng, lãi dương vượt VN30 và sụt giảm tối đa không quá 10%. Chưa đủ quan sát thì chưa kết luận. Giai đoạn này đã được xem, không tiếp tục dùng làm kiểm định độc lập cho mô hình điều chỉnh sau đó.

## Giới hạn

Giá điều chỉnh, ngày công bố ước tính, suy sàn từ giá, khối lượng mở cửa ước tính và thiếu dữ liệu khi ngừng giao dịch có thể làm sai kết quả. Nếu dấu kiểm tra dữ liệu, đặc trưng cũ hoặc đường vốn đối chứng thay đổi, lệnh dừng trước khi chấm giai đoạn cuối. Khóa giao thức phục vụ tái lập lần chạy này. Dùng giao thức mới và dữ liệu tương lai riêng khi đổi mẫu hoặc tiêu chí.
