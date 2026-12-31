# Kiểm chứng StockAssistant cho tài khoản cá nhân

P41–P46 tạm dừng. Đây là đợt theo dõi mô phỏng, không đặt lệnh giao dịch thật. Giữ nguyên mã src và khóa P40. Mốc NAV đầu là cuối 30/12/2026. Sổ mở rộng được tạo sáng 31/12 khi phiên chưa kết thúc, trước khi ghi nhận bất kỳ lợi nhuận ngày nào. VN30 dưới MA200 tại mốc đầu, sổ trống và không có lệnh chờ.

## Phạm vi cố định

- Chín mức vốn ban đầu từ 2 đến 10 triệu đồng, cách nhau 1 triệu. Mỗi sổ được giữ tối đa một mã hoặc tiền mặt. Không nộp thêm, không vay, lãi lỗ được giữ trong sổ. Các sổ là những tình huống riêng, không cộng dồn vốn.
- 27 sổ chiến lược gồm P24 Ridge H60 làm đối chứng chính, P35 Beat xếp hạng khả năng vượt VN30 và P36 Fit dùng điểm P24 cùng bộ chọn lô đã có. Cùng 9 sổ xếp hạng mức tăng 20 phiên và 288 sổ chọn ngẫu nhiên. 32 hoán vị cho mỗi mức vốn, sinh từ hạt giống cố định theo ngày và danh sách mã đủ điều kiện. VN30 là tham chiếu thị trường, chưa trừ phí.
- Cùng bộ lọc VN30 trên MA200, xét lại sau 10 phiên hoặc khi quay lại thị trường. Khớp từ phiên sau, lô 100, phí 0,15% và trượt giá 0,10% mỗi chiều, thuế bán 0,10%. Đó là giả định của P40. Giá điều chỉnh và thanh khoản ước lượng có thể gây sai lệch về số lô và khả năng khớp. Thành phần HOSE lịch sử được ước lượng.
- Kiểm tra vận hành sau ít nhất 60 phiên và 10 vị thế đóng hoàn toàn mỗi sổ. Khi đủ 250 phiên và số vị thế, đánh dấu ba tiêu chí định lượng đã đề xuất gồm CAGR cao hơn VN30 ít nhất 5 điểm phần trăm, Sharpe từ 1 và sụt giảm tối đa không quá 20%. Cần xem thêm so sánh theo cặp, chi phí, biến động theo vốn và thời gian. Không tự nâng cấp hoặc chọn mức vốn tốt nhất từ bảng kết quả.

## Chạy trên bản sao riêng của nhánh validation/personal-one-stock

Sử dụng môi trường khóa P40 và cấu trúc dữ liệu của [P35–P40](RELATIVE.md). Dùng Python 3.12.16, phiên bản thư viện ghi trong reports/independent/seal.json. Chép nguyên các tệp trong reports từ gói riêng vào bản sao sạch, giữ nguyên byte của các khóa và initial.csv. Không ghi đè sổ khác. Không chạy init khi đã có sổ. Lệnh init chỉ dành cho khởi tạo mới từ mốc P40 và sẽ từ chối ghi đè.

Sau 17 giờ Việt Nam, khi có dữ liệu đầy đủ và đã chốt cho cả hai chỉ số, cổ phiếu, dòng tiền và các đầu vào liên quan đến ngày cần ghi nhận, thay YYYY-MM-DD bằng ngày giao dịch vừa đóng cửa.

```powershell
python -m scripts.personal_check update --data data --as-of YYYY-MM-DD --lock dab99664eb869487d8bd8cea72144e056d8693e98e8a3f2fc5c985adcdff8d13
```

Lệnh đọc dữ liệu cục bộ và ghi vào reports/personal/forward theo phiên bản và ngày. Không tải dữ liệu, gửi cảnh báo, tạo lịch hoặc kết nối môi giới. Xem overview.csv, results.csv, journal.csv, orders.csv, fills.csv và manifest.json. Muốn theo dõi tiến cứu, lưu bản ghi sau từng lần chốt phiên trước lần mở cửa kế tiếp. Ghi bù phải được ghi nhận là hồi cứu. Lệnh từ chối khóa sai, thay đổi đầu vào đã khóa, thiếu ngày dự báo, thiếu giá đánh dấu vị thế hoặc độ phủ dưới 90% trung vị 20 phiên trước. Các kiểm tra này không đảm bảo phát hiện mọi mã còn thiếu. Nếu dữ liệu nhà cung cấp điều chỉnh lại, giữ sổ gốc và kiểm tra nguồn, không sửa khóa để bỏ qua lỗi.

## Kiểm tra lại lịch sử

```powershell
python -m scripts.personal_check history --data data --root reports/personal_replay
python -m pytest tests/test_personal.py tests/test_relative.py
```

Dùng đúng dữ liệu đến 30/10/2026 theo dấu vân tay P40. runs.csv chứa toàn kỳ và phép tăng trượt giá 20 điểm cơ bản mỗi chiều cho các phương pháp không ngẫu nhiên. nav.csv và fills.csv sử dụng chi phí cơ sở cho bốn phương pháp này. restarts.csv chứa 19 lần khởi tạo bằng tiền mặt cách nhau 63 phiên, mỗi lần theo dõi 250 khoảng lợi nhuận. Gói riêng có thêm comparison.csv và paired_windows.csv tổng hợp theo cặp cùng vốn và ngày. Các cửa sổ và mức vốn có tương quan cao. Tần suất thắng không phải xác suất dự báo và không phải 171 phép thử độc lập.
