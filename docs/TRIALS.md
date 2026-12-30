# P23–P28 · Khớp lệnh, hiệu chỉnh xác suất và kiểm định tiếp theo

Chạy tại thư mục gốc với dữ liệu như [P16–P22](RELIABILITY.md). Đặt raw, raw_former, flows, fundamentals và universe.parquet trong data. Cần nav.csv của P16–P22 trong thư mục đối chứng. Dùng đầu ra mới cho mỗi lần nghiên cứu. Các lệnh chỉ xử lý tệp cục bộ.

```powershell
python -m src.research.trials --data data --reference reports/reliability/HOSE_20261030 --output reports/trials/HOSE_20261030
python -m scripts.rank_control --data data --output reports/trials/HOSE_20261030
python -m src.paper.registry --data data --origin 2026-10-30 --as-of 2026-12-29
python -m src.paper.registry --data data --as-of 2026-12-29
streamlit run dashboard/app.py
```

Lệnh đầu kiểm tra dấu vân tay tập phát triển, huấn luyện lại H60 và đối chiếu hai đường NAV gốc. Lệnh thứ hai chạy đối chứng hoán vị. Hai lệnh tiếp theo tạo lần lượt bản phát lại lịch sử và sổ mới tại ngày khóa. Lệnh cuối mở tab Nghiên cứu. Không có kết nối tới tài khoản chứng khoán, tự động đặt lệnh hay chọn mô hình để triển khai.

## P24 · Kế hoạch mua được chốt từ cuối phiên

- baseline tái hiện cách khớp cũ. commit chốt mã và số lượng từ cuối phiên, dự phòng 7% biến động giá cộng phí. Mỗi mã tối đa ngân sách NAV/k, lô 100, tối đa 500.000 cổ phiếu. Được dùng tiền đã có và tiền chắc chắn về trước lần khớp tiếp theo. Khi chờ bán hoặc chờ tiền, thử lại danh sách của lần cân bằng tại cuối ngày. Không chuyển sang mã dự phòng dựa trên giá mở cửa vừa quan sát. Phần mua chưa khớp hết hạn sau phiên, phần bán tiếp tục chờ.
- Kế thừa phí 0,15% mỗi chiều, thuế bán 0,10%, trượt giá 0,10% mỗi chiều. Độ trễ giữ cổ phiếu và tiền bán đều 3 bước phiên mở cửa. Bộ lọc VN30 trên MA200, tái cân bằng 10 phiên. Đây là các giả định mô phỏng cố định. Xem thêm [tài liệu giao dịch cơ sở của SSI](https://www.ssi.com.vn/khach-hang-ca-nhan/krx-thi-truong-co-so-faq) về đơn vị lô.
- Dữ liệu người dùng có giá điều chỉnh và khối lượng ngày. Hạn mức mặc định là 1% khối lượng bình quân 20 phiên trước, làm tròn xuống theo lô. Dùng cờ ngày không có giao dịch để chặn khớp. Dùng khoảng cách 6,5% với giá tham chiếu làm đại diện rủi ro chạm biên. Sàn ước lượng theo quý trước. Không tái dựng được hàng đợi, độ ưu tiên, giá mở cửa chưa điều chỉnh, phiên ATO thực hay lịch sử từng lần thay quy chế.
- median đổi bình quân thành trung vị. thin hạ tỷ lệ xuống 0,1%. cost cộng 20 điểm cơ bản mỗi chiều. stress kết hợp cả ba. Chuỗi giao dịch có thể đổi sau khi làm tròn lô. Chi phí cao hơn không nhất thiết cho kết quả thấp hơn ở mọi kịch bản.
- Tùy chọn `--auction file.parquet` cho lệnh đầu nhận mỗi ngày/mã một dòng với date, symbol, price, bid_cap, ask_cap. Hai cột cuối là giới hạn có thể mua và bán tính bằng cổ phiếu do nguồn ngoài ước tính riêng cho lệnh giả định. Cần đủ mọi dòng của bảng giá trong giai đoạn, kể cả các dòng không khớp ghi hai hạn mức bằng 0. Giá tại các dòng có hạn mức phải khớp giá mở cửa cùng cơ sở điều chỉnh. Từ chối dữ liệu thiếu, trùng, vượt khối lượng ngày hoặc sai giá. Không điền tổng khối lượng ATO vào hai cột. baseline vẫn dùng dữ liệu đối chứng cũ. Các nhánh thay thế thanh khoản bị bỏ khi có tệp này.
- orders.csv ghi từng lần thử, journal.csv lưu tiền mặt, NAV và lệnh cho phiên kế tiếp. baseline có thể chứa cả mã dự phòng chưa dùng, không có số lượng mua chốt trước. fills.csv chỉ ghi lượt khớp. results.csv đếm từng lần bán ở n_trades, kể cả khớp từng phần.

## P23 · Cùng ứng viên và cùng lịch

Dự báo sự kiện lợi nhuận sau phí dương từ mở cửa t+1 đến mở cửa t+61. Giữ ứng viên top 15 có ít nhất hai mô hình đồng thuận như P17. Mỗi 21 phiên hiệu chỉnh lại, dùng tối đa 504 ngày trước đã biết kết quả và ít nhất 126 ngày huấn luyện. Nhãn của 61 phiên cuối không được đưa vào. folds.csv lưu ngày trưởng thành của nhãn mới nhất. Mỗi quan sát là một mã trong một ngày. Các kỳ hạn chồng lấn nên số quan sát không tương ứng với số phép thử độc lập.

raw là xác suất P17, prior là lịch sử chung của top 15, constant là tỷ lệ có lãi của mẫu huấn luyện, platt là hồi quy logistic trên logit, isotonic là hồi quy đơn điệu, beta là hiệu chỉnh trên log(p) và −log(1−p) với hệ số không âm. calibration.csv tính Brier, log loss và sai số hiệu chỉnh tuyệt đối có trọng số theo 10 khoảng (ECE). Cả ba càng nhỏ càng tốt. Dự đoán cố định 0,5 có Brier đúng 0,25. calibration_tests.csv so sánh sai số trung bình theo ngày với raw.

Cả nhóm hiệu chỉnh khởi tạo bằng tiền mặt vào ngày đầu cùng có dự báo. same_start không lọc. matched yêu cầu đúng nhóm ứng viên đủ điều kiện. Sáu nhánh còn lại dùng ngưỡng 50% khi mua mới. Không so trực tiếp tổng lãi nhóm này với các sổ khởi tạo năm 2021.

## P25–P27 · Chẩn đoán

- attribution.csv đối chiếu tiền bán cộng giá trị cuối của vị thế còn giữ, trừ tiền mua và mọi chi phí, với chênh lệch NAV. gain_share dùng tổng lãi của các mã dương làm mẫu số. omit1 và omit3 chạy lại sau khi loại các mã đóng góp nhiều nhất của commit. Đây là lựa chọn hồi cứu, chỉ dùng để đo mức phụ thuộc.
- vol hạ ngân sách mua mới theo tỷ lệ 15% chia biến động năm hóa 20 phiên của VN30, tối đa 1. stop phát lệnh bán và nghỉ 20 phiên khi NAV giảm từ 10% so với đỉnh 126 phiên. Tiếp tục nghỉ nếu còn vi phạm khi xét lại. both áp dụng cả hai. Mức giảm thực tế có thể vượt ngưỡng khi giá biến động hoặc chưa bán được.
- horizons.csv so tương quan thứ hạng H60 với lợi nhuận gộp sau 5, 10, 20, 60 và 120 phiên trên cùng lịch bắt đầu. Bỏ quan sát thiếu giá đầu hoặc cuối. age.csv giữ điểm gốc và đo sáu khoảng 20 phiên liên tiếp. ic_year.csv dùng các nhãn H60 đã có theo năm phát tín hiệu, gồm năm cuối chưa đủ. Tương quan dương không đảm bảo danh mục k mã có lãi.
- paired.csv lấy 2.000 mẫu theo khối tròn 20 và 60 phiên, so lợi nhuận ngày với commit hoặc matched. Khoảng đồng thời chỉ bao phủ nhóm phép so sánh trong cùng cửa sổ. horizon_intervals.csv dùng khối 120 phiên. Không hiệu chỉnh toàn bộ ý tưởng từng thử trước đây.
- rank_control.csv đảo ngẫu nhiên danh sách từng phiên, trong top 15 hoặc toàn bộ tập mã đủ điều kiện, giữ nguyên cơ chế khớp commit. Mỗi trường hợp có 200 lần chạy cho từng mức vốn. Seed lấy từ 20261230, k và chỉ số lần chạy. Khác biệt còn phản ánh tốc độ thay mã, tiền nhàn rỗi và thời gian nắm giữ. Đây là đối chứng mô phỏng, không phải p-value hay phép thử độc lập ngoài mẫu.

## P28 · Theo dõi sau ngày khóa

Với dữ liệu mới, chỉ tăng ngày `--as-of` đến phiên có đầy đủ dữ liệu và giữ nguyên thư mục `--registry`. Mốc mặc định 29/12/2026 đã được quan sát nên chỉ phiên sau đó mới thuộc giai đoạn theo dõi mới. Lưu riêng 32 sổ gồm các cấu hình cố định, không bao gồm loại mã hồi cứu và đối chứng cùng ngày khởi tạo. Mỗi lần chạy tính lại từ mốc gốc, ghi thư mục theo phiên bản và ngày kết thúc. Phiên bản gồm mã nguồn trong src, định nghĩa chính sách, giao thức và phiên bản thư viện. Không lưu trọng số nhị phân. manifest.json liên kết phiên trước và lưu dấu vân tay, signals.csv lưu xác suất, journal.csv lưu quyết định.

Chỉ dùng một tiến trình ghi mỗi thư mục. Chạy lại cùng ngày không nhân đôi sổ. Khi dữ liệu quyết định cũ bị chỉnh, chương trình dừng và yêu cầu dùng thư mục khác. Nếu mã hoặc môi trường đổi, kiểm tra mã phiên bản trước khi so sánh. Cờ review chỉ cho biết đã đủ 60 phiên và 10 vị thế đóng hoàn toàn để xem xét. Không tự triển khai. Điểm mới trong ngày không có giao dịch không xác nhận được chất lượng lựa chọn mã.
