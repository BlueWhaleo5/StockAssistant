# P16–P22 · Kiểm định H60 và sổ giả lập song song

Đây là các thí nghiệm trên dữ liệu lịch sử. Mô hình H60 xếp hạng lợi nhuận từ giá mở cửa phiên t+1 đến mở cửa phiên t+61. P17 đo xác suất có lãi sau chi phí ở kỳ hạn này. Thời gian nắm giữ của sổ thay đổi theo xếp hạng và trạng thái thị trường. Xác suất trên ứng viên không đo tỷ lệ thắng của lệnh hoặc mục tiêu tăng 2% trong 5 phiên.

## Chạy lại

Cài theo README, dùng cùng phiên bản như [lần kiểm định trước](ROBUSTNESS.md). Chuẩn bị [bộ dữ liệu lịch sử](HISTORICAL_VALIDATION.md) trong data và kết quả validation đúng kỳ. Thay đường dẫn validation bên dưới bằng thư mục thực sự chứa nav.csv. Dùng thư mục đầu ra riêng cho mỗi cấu hình.

```powershell
python -m src.research.reliability --data data --validation reports/validation/HOSE_20261030 --output reports/reliability/HOSE_20261030
python -m src.paper.diagnostics reports/reliability/HOSE_20261030
python -m src.research.exit_stress --data data --output reports/reliability/HOSE_20261030
python -m src.paper.forward --data data --as-of 2026-12-29 --output reports/shadow/HOSE_20261229
streamlit run dashboard/app.py
```

Lệnh đầu kiểm tra dấu vân tay tập phát triển và đường NAV của cả hai đối chứng. Có thể dùng `--through YYYY-MM-DD` để giới hạn phiên ghi sổ, sau đó tăng ngày hoặc bỏ tham số để tiếp tục. Phân tích tín hiệu luôn dùng cả tập phát triển đến 30/10/2026. Nên dùng ít nhất 61 phiên để xuất bootstrap. Lệnh thứ hai thống kê số phiên còn lệnh bán khi đóng cửa. Kể cả lệnh khớp ngay sáng hôm sau cũng có một lần chờ. Lệnh thứ ba chạy lại đối chứng rồi cho phép bán 100 cổ phiếu nếu hạn mức nguyên từ 1 đến 99. Quy tắc mua giữ nguyên. Đây là giả định lạc quan.

Lệnh thứ tư khởi tạo sổ mới bằng tiền mặt lúc đóng cửa 30/10/2026, dùng cả lịch sử để ước lượng tín hiệu. Sau khi cập nhật dữ liệu, tăng ngày `--as-of` và giữ nguyên `--output`. Chỉ chạy một tiến trình ghi mỗi thư mục. Mô hình và điểm quá khứ được tính lại để kiểm tra thay đổi, chỉ phiên mới được ghi tiếp vào paper.sqlite. Khi dữ liệu quá khứ bị điều chỉnh, dùng thư mục mới và đối chiếu hai lần chạy. Giữ cả lineage.json và cơ sở dữ liệu nếu muốn tiếp tục sổ. Chỉ dùng dữ liệu có đủ lịch giao dịch, chương trình không tự phát hiện ngày bị thiếu đồng thời ở cả hai chỉ số. Không có lịch chạy tự động, kết nối môi giới hay gửi thông báo. Có thể xem CSV đã xuất bằng cách chép hai thư mục reliability và shadow vào reports.

## Thiết kế

- Đối chứng baseline dùng Ridge với 2 triệu đồng và một mã, Ensemble với 10 triệu đồng và tối đa năm mã. alternate đổi mô hình giữa hai mức vốn. Chỉ mở vị thế khi VN30 trên MA200. Xét lại sau 10 phiên hoặc khi quay lại thị trường, giữ mã trong nhóm 2k. Phí giả định mỗi chiều 0,15%, trượt giá 0,10% mỗi chiều, thuế bán 0,10%. Giữ tối thiểu 3 bước phiên và chờ tiền bán 3 bước phiên theo cấu hình. Khớp lô 100 ở giá mở cửa sau tín hiệu. Giá điều chỉnh, sàn ước lượng theo quý trước, khối lượng dựa trên 20 phiên trước và cờ có giao dịch của ngày khớp. Không có sổ lệnh ATO.
- P17 xét 15 mã đầu mỗi phiên. agree đòi ít nhất hai trong ba mô hình Ridge, LightGBM và LambdaRank xếp mã vào nhóm 10% đầu. ready chỉ yêu cầu đủ lịch sử theo số phiếu. matched kết hợp hai điều kiện. confidence thêm xác suất từ 50% trở lên. Ước tính trung bình tỷ lệ có lãi từng ngày trong 504 phiên, trễ 61 phiên, tối thiểu 60 ngày có quan sát cho nhóm và co về trung bình chung với trọng số 20 ngày. Chỉ lọc danh sách mua mới. Hãy so confidence với matched để tách riêng ngưỡng. calibration.csv bỏ qua nhãn chưa biết, Brier thấp hơn là tốt hơn.
- P16 đo tác động của việc bỏ từng nhóm biến trên Ridge. Mỗi cửa sổ ngoài huấn luyện 3 năm, đánh giá 6 tháng. Dùng 126 phiên cuối trong tập huấn luyện để chọn một nhóm bỏ nếu RankIC tăng hơn 0,002. Cả hai ranh giới đều cách ly 61 phiên. Đọc selection.csv và feature_ic.csv. So selected với Ridge cùng mức vốn.
- P18 dynamic dùng RankIC đã quan sát trong 504 phiên theo trạng thái VN30, co về lịch sử chung với trọng số 60 phiên, sau đó chuẩn hóa bằng softmax. So với Ensemble tĩnh. adaptive thay Ridge bằng selected trong phép trộn. combined dùng adaptive và P17, P19, P20. without_gate bỏ P17 khỏi combined.
- P19 friction hạ hạn mức từ 1% xuống xấp xỉ 0,1% khối lượng bình quân và cộng trượt giá mỗi chiều bằng 5 điểm cơ bản cộng nửa độ biến động 20 phiên nhân căn tỷ lệ tham gia, tối đa 1%. Đo tác động tổng hợp của chi phí, giao dịch bị bỏ và đường đi danh mục.
- P20 allocation tối thiểu hóa phương sai với phạt lệch khỏi chia đều, ước lượng Ledoit–Wolf trong 60 phiên gần nhất. Chỉ cấp ngân sách cho mã mới, giới hạn 35% mỗi mã với k=5 và giảm quy mô theo mục tiêu biến động năm 25%. Mã giữ lại có thể khiến tổng rủi ro vượt mục tiêu. Thiếu 40 phiên hoặc một mã có dưới 30 quan sát thì dùng chia đều. Giới hạn lô có thể làm mất cơ hội mua.
- P21 drift.csv cảnh báo khi PSI của 63 phiên gần nhất so với 126 phiên đầu vượt 0,2 hoặc RankIC đã đáo hạn trung bình 63 phiên âm với ít nhất 50 quan sát. Phân phối điểm xếp hạng có thể rất ổn định dù dự báo kém. Cảnh báo chỉ để theo dõi.
- P22 ghi nguyên tử 24 sổ mỗi phiên. journal.csv ghi tiền, NAV và số vị thế, fills.csv ghi từng lượt khớp. Trong results.csv, n_trades đếm lượt bán kể cả bán từng phần, active đếm tỷ lệ phiên còn cổ phiếu. NAV cuối kỳ định giá theo giá đóng cửa gần nhất. Không ép thanh lý. Sharpe bằng 0 khi chuỗi không biến động chỉ là giá trị quy ước.

## Đánh giá

paired.csv đo chênh lệch lợi nhuận ngày so với baseline cùng k, trừ các dòng ghi rõ cặp so sánh. Lấy mẫu lại 2.000 lần theo khối vòng tròn 20 và 60 phiên. lo và hi là khoảng 95% từng cặp, joint_lo và joint_hi là khoảng đồng thời trong nhóm phép so sánh. Đây là phân tích khám phá trên giai đoạn đã xem. Các khoảng không hiệu chỉnh cho mọi ý tưởng từng thử trước đây. Giai đoạn sau 30/10/2026 cũng đã được xem trong nghiên cứu trước. Chưa có quan sát mới độc lập để quyết định thay mô hình đang dùng.
