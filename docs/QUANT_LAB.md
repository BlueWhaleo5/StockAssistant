# Phòng nghiên cứu cổ phiếu HOSE

## Chạy trên Windows

Từ thư mục dự án, dùng Python 3.11 hoặc 3.12. Lab ghi kết quả riêng, không gửi thông báo hoặc thay đổi sổ giấy.

```powershell
python -m pip install -e ".[dev]"
python -m src.research.lab --demo
python -m src.research.lab --demo --capital 2000000 --k 1 --horizons 10
python -m streamlit run dashboard/app.py
```

Trong tab Nghiên cứu, chọn lần chạy rồi chọn đường vốn muốn xem. Nguồn được ghi trong tên thư mục và báo cáo.

| Cách chạy | Mục đích |
|---|---|
| `--demo` | Kiểm tra hệ thống bằng 16 mã giả, 650 ngày trong tuần, 1 năm huấn luyện, 1 seed. Không diễn giải là hiệu quả trên thị trường. |
| `--cached` | Khảo sát dữ liệu cũ (PROXY). Cần features.parquet, giá từng mã, VNINDEX và VN30. Danh sách hiện tại, giá đã điều chỉnh, ước lượng khối lượng mở cửa bằng 1% khối lượng trung bình 20 phiên trước khi có giao dịch. Không dùng để xác nhận lợi nhuận khả thi. |
| `--input data/execution/hose.parquet` | Đọc bảng LOCAL từ nhà cung cấp của bạn. Dữ liệu gốc phải đúng thời điểm. Lab có thể kiểm tra cấu trúc, không chứng minh nguồn dữ liệu không hồi tố. |

Nếu cần tạo cache, chạy lần lượt trong môi trường có quyền truy cập KBS và VCI.

```powershell
python -m src.data.universe
python -m src.data.fetch
python -m src.data.quality
python -m src.features.build
python -m src.research.lab --cached --horizons 10 20 60
```

Giữ riêng dữ liệu kiểm chứng cuối cùng bằng cách cắt bảng LOCAL trước ngày bắt đầu kiểm chứng. Lab sử dụng hết lịch sử đầu vào. Không chọn chiến lược sau khi đã xem giai đoạn kiểm chứng rồi gọi đó là kiểm chứng độc lập.

## Bảng LOCAL

Mỗi mã một dòng cho mỗi ngày có dữ liệu. Tất cả ngày giao dịch phải xuất hiện trong tập ngày chung, kể cả giai đoạn thị trường xấu. Dùng ngày địa phương không múi giờ, theo đúng lịch sàn, có cả mã đã rời sàn. Ví dụ cấu trúc có trong hàm `demo()` ở `src/research/lab_data.py`.

| Cột | Đơn vị và quy ước |
|---|---|
| date, symbol | Ngày phiên và mã viết hoa, khoá duy nhất |
| open, high, low, close, reference | Nghìn đồng, chưa điều chỉnh. Reference là giá tham chiếu của phiên, đã xét quyền theo sàn |
| volume, open_capacity | Số cổ phiếu cả phiên và mức tối đa có thể khớp lúc mở cửa cho mỗi chiều. Ghi 0 khi không khớp. Không lấy khối lượng cuối ngày để đặt hạn mức |
| vn30, vnindex | Điểm đóng cửa, đồng nhất trong từng ngày |
| eligible | 1 nếu thuộc tập được phép chọn vào cuối ngày, 0 nếu không. Giữ lại dữ liệu giá để định giá vị thế chưa bán |
| split | Số cổ phiếu mới trên một cổ phiếu cũ, 1 khi không có sự kiện. Chỉ hỗ trợ điều chỉnh số lượng ngay, không hỗ trợ quyền mua hoặc cổ phiếu chờ về |
| dividend, pay_date | Cổ tức tiền ròng **đồng** trên mỗi cổ phiếu cũ vào ngày không hưởng quyền, ngày đầu tiền khả dụng lúc mở cửa. Mặc định 0 và NaT |
| ep, sue, ni_yoy_eq, published | Tùy chọn. Cần cả 3 chỉ số để kích hoạt mô hình cơ bản, kèm ngày công bố muộn nhất của số liệu. Chỉ dùng sau ngày công bố, tối đa 200 ngày |

## Thiết kế kiểm định

- Mặc định 10 triệu đồng, 5 mã, lô 100, xem xét mỗi 10 phiên, giữ nếu còn trong top 10. VN30 dưới hoặc bằng MA200 thì phát lệnh thoát. Mốc so sánh là VN30 giá đóng cửa, không phí, không đầu tư trực tiếp. Đây không phải ETF tổng lợi nhuận.
- Tính tín hiệu với chuỗi điều chỉnh tiến, định giá sổ bằng giá giao dịch. Nhãn mở cửa đến mở cửa giả định tái đầu tư cổ tức tại mở cửa ngày không hưởng quyền. Sổ thực hiện mô phỏng ghi khoản phải thu đến ngày tiền khả dụng. Số lượng lẻ phát sinh sau chia tách chưa mô phỏng sổ lệnh riêng.
- Cửa sổ huấn luyện 3 năm với dữ liệu LOCAL/PROXY, kiểm tra 6 tháng, bỏ h+1 phiên trước mỗi lần kiểm tra. Không dùng nhãn chưa biết khi ước lượng lợi nhuận. Ridge, LightGBM và LambdaRank dùng cùng tập kiểm tra. LambdaRank nhóm theo ngày, nhãn 5 mức. Ensemble lấy trung bình thứ hạng. Từ 20 phiên có thêm Ridge cơ bản nếu đủ cột. Random là một mốc đối chứng đơn lẻ.
- Phiên bản allocated chỉ phân bổ phần vốn dành cho các vị thế mở mới. Lợi nhuận vượt trung bình ước lượng từ nhóm 10% điểm của các dự báo ngoài mẫu đã có kết quả, rủi ro từ Ledoit-Wolf trên 60 phiên. Tối ưu SLSQP với phạt rủi ro và chi phí mua. Nếu thiếu 30 quan sát, dùng phân bổ mặc định. Cho phép giữ tiền, làm tròn xuống lô chẵn. Chưa tối ưu đồng thời các vị thế đang giữ.
- Mặc định mua/bán ở mở cửa kế tiếp, bỏ mua khi tăng từ 6,5% và hoãn bán khi giảm từ 6,5% so với tham chiếu. Đây là ngưỡng bảo thủ, chưa mô phỏng hàng đợi hay đúng bước giá trần sàn. Lệnh bán thiếu khối lượng được chuyển tiếp, phần dư của lệnh mua khớp một phần bị hủy. Phí 0,15% mỗi chiều, thuế bán 0,1%, trượt giá giả định 0,1% mỗi chiều. Giá trị sổ bao gồm tiền chờ về. Không ứng trước. Chỉ mô phỏng mở cửa nên dùng T+3 cho bán và tái sử dụng tiền. Điều chỉnh theo hợp đồng môi giới trong config/settings.yaml.
- Đọc `reports/lab/<lần chạy>/report.json`, `equity.csv`, `fills.csv` và `predictions_<h>.parquet`. Top excess là lợi nhuận tương đối trước phí, chỉ tính ngày đủ nhãn Top K. Xem số nhãn thiếu và số lần định giá theo giá cũ. RankIC dùng tương quan Spearman, HAC dùng độ trễ h−1. DSR chỉ xét những cấu hình trong lần chạy, có tương quan, chưa hiệu chỉnh toàn bộ lịch sử thử nghiệm. Mức sụt giảm tính theo giá đóng cửa. Vị thế cuối kỳ chưa thanh lý. Lợi nhuận lệnh bán riêng không gồm tiền cổ tức, NAV có gồm.

## Chuyển phiên bản

Sao lưu database và cấu hình trước khi dùng nhánh mới cho lịch chạy hằng ngày. Không cần reset. Sổ đã có được đọc tiếp với mặc định mới, các giao dịch cũ không được tính lại. Ghi nhận ngày chuyển phiên bản khi so sánh hiệu suất. Paper hằng ngày vẫn dùng nguồn giá cũ, chưa tự nhập bảng LOCAL. Ảnh chụp danh sách mã bắt đầu được lưu từ lần refresh mới. Thiếu ảnh hợp lệ khi chạy bù thì không tạo bảng xếp hạng ngày đó. Tiền ảo vẫn có thể chứa phiên chạy bù, chỉ dự báo gắn replay_ bị loại khỏi RankIC trực tiếp. Các phiên chạy bù cũ không tự đổi nhãn.
