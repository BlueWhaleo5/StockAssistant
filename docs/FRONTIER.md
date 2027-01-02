# P29–P34 · Thử nghiệm kỳ nắm giữ, chi phí và độ ổn định

## Chạy lại

Dùng cùng dữ liệu HOSE và môi trường như [P24](TRIALS.md). Thư mục đối chứng cần nav.csv của P23–P28, bao gồm commit và cost cho cả hai mức vốn. Chọn thư mục đầu ra mới cho mỗi lần chạy.

```powershell
python -m src.research.frontier --data data --reference reports/trials/HOSE_20261030 --output reports/frontier/HOSE_20261030
streamlit run dashboard/app.py
```

Có thể chép riêng thư mục reports/frontier chứa kết quả vào bản sao dự án để xem trong tab Nghiên cứu. Không ghi đè thư mục đang dùng. Lệnh nghiên cứu kiểm tra dấu vân tay dữ liệu đến 30/10/2026, huấn luyện lại H60 và so sánh bốn đường NAV với kết quả P24. Nếu dữ liệu khác, tạo nghiên cứu mới với đối chứng tương ứng. Không sửa khóa để bỏ qua kiểm tra.

Các thay đổi chỉ áp dụng cho nghiên cứu lịch sử. Không đổi cấu hình giao dịch hằng ngày, không ghi sổ hiện có. P28 nhận diện phiên bản theo toàn bộ mã nguồn src nên lần chạy registry sau khi cập nhật sẽ tạo phiên bản riêng. Không gộp các phiên bản. Các thử nghiệm P29–P34 chưa được bật trong sổ P28.

## Đọc bảng

Trong results.csv, k1 là Ridge H60 với 2 triệu đồng, k5 là Ensemble H60 với 10 triệu đồng. Cột start là ngày khởi tạo bằng tiền mặt. So sánh cùng k, ngày bắt đầu và mức trượt giá. Lợi nhuận trong CSV ở dạng thập phân. Dữ liệu VN30 và VN-Index trong nav.csv là chỉ số tham khảo, chưa trừ chi phí. Dùng giá điều chỉnh và khối lượng ngày, ước lượng sàn theo quý trước. Không có thông tin hàng đợi hoặc khối lượng đấu giá mở cửa thực.

| Nhánh | Quy tắc |
|---|---|
| commit | Đối chứng P24. Chốt mã, khối lượng cuối ngày. Xét lại sau 10 phiên, giữ mã còn trong nhóm 2k. |
| fixed5, fixed10, fixed20, fixed40 | P30. Đặt bán khi tuổi ở lần mở cửa tiếp theo đạt 5, 10, 20 hoặc 40 phiên. |
| adaptive | P30. Mỗi cuối phiên, tuổi mục tiêu là 40 nếu mã còn trong top k, 20 nếu xếp từ k+1 đến 2k, còn lại 10. |
| buffer4 | P32. Giữ mã trong nhóm 4k thay vì 2k tại lần xét lại. |
| cost | P32. Hoãn thay mã nếu phần lợi nhuận tăng ước tính không đủ bù chi phí. |
| adaptive_cost | Kết hợp hai điều kiện trên cơ sở adaptive và cost. Không hoãn sau mốc 40 phiên. |
| alpha | P29. Thêm bốn biến cho Ridge. Với k5 chỉ thay thành phần Ridge trong Ensemble. |
| hmm | P33. Chặn mua mới khi xác suất trạng thái biến động cao từ 70%. |
| matched | Đối chứng P24 bắt đầu cùng ngày với P31. |
| eligible | Cùng ngày với matched, chỉ chấp nhận ứng viên thuộc top 15 có dự báo P31. |
| meta | Thêm điều kiện xác suất P31 từ 50% vào eligible. |
| integrated | Kết hợp alpha, adaptive_cost, P31 học lại trên thứ hạng mới và bộ lọc P33. |

Tất cả dùng điều kiện VN30 trên MA200 của P24. Khi thị trường không đạt điều kiện, sổ phát lệnh bán. Vì vậy thời gian giữ thực tế có thể ngắn hơn mục tiêu. Thanh khoản hạn chế có thể kéo dài thời gian giữ. Các nhánh P30 cũng xét lại khi vị thế hết hạn, nên số ngày giữa hai lần đánh giá danh mục có thể khác P24.

## P30 và P32

Chi phí gốc mỗi chiều gồm phí 0,15% và trượt giá 0,10%, cộng thuế bán 0,10%. Tại thời điểm quyết định, quy tắc cost so chênh lệch lợi nhuận kỳ vọng 10 phiên của nhóm xếp hạng với tổng chi phí một lần bán và mua. Dùng mốc 0,60% ở mức cơ sở. Ước lượng từ 252 phiên, trễ 11 phiên, tối thiểu 63 quan sát theo ngày cho mỗi nhóm có biên k, 2k, 4k, 6k. Co chênh lệch về 0 một nửa. So từng vị thế yếu với mã thay thế xếp cao sau khi trừ chỗ trống. Không giữ thêm nếu rơi ngoài nhóm 6k, thiếu ước lượng hoặc không có mã so sánh. Mã so sánh có thể không đủ điều kiện khớp thực tế. Đây là ước lượng trước giao dịch.

stress.csv chạy lại từng sổ với trượt giá cộng thêm 0, 10, 20 và 40 điểm cơ bản mỗi chiều. Trong bảng cũ của P24, cost tương ứng commit cộng 20 điểm cơ bản. Trong bảng mới, cost là quy tắc hoãn thay mã. Chênh lệch lợi nhuận phản ánh cả thay đổi khối lượng, lựa chọn và thời điểm giao dịch. Có thể không đơn điệu vì lô 100 và số dư tiền mặt.

fees gồm toàn bộ phí, thuế và trượt giá theo đồng. cost_rate cộng tỷ số chi phí từng lượt trên NAV cuối phiên liền trước rồi nhân 250 chia số khoảng lợi nhuận. turnover tính tương tự trên tổng giá trị mua và bán. n_trades, median_hold và mean_hold tính theo từng lượt bán, gồm bán từng phần. checks và deferred đếm lần xét và hoãn, có thể lặp lại trên cùng vị thế. Không suy ra số giao dịch tiết kiệm trực tiếp từ deferred.

## P29, P31 và P33

- P29 thêm vị trí đóng cửa trong biên độ 10 phiên, đảo chiều qua đêm 5 phiên, căn trung bình bình phương phần âm của lợi nhuận 20 phiên đổi dấu và xu hướng trong phiên 20 phiên. Xếp hạng chéo theo ngày, huấn luyện Ridge 3 năm, đánh giá 6 tháng, cách ly 61 phiên. factor_ic.csv và factor_tests.csv đo tương quan thứ hạng chéo từng ngày với H60. downside_residual chỉ để chẩn đoán sau khi loại phần tuyến tính theo thứ hạng biến động thấp, không dùng làm biến huấn luyện.
- P31 ước tính xác suất có lãi sau chi phí cơ sở từ mở cửa t+1 đến mở cửa t+21 của top 15. Hồi quy logistic chuẩn hóa, dùng thứ hạng, đồng thuận, độ phân tán, thanh khoản, biến động, lợi nhuận 5 phiên và độ rộng thị trường. Huấn luyện lại mỗi 21 phiên, tối đa 504 phiên trước đã có nhãn và tối thiểu 126 ngày. Giữ nguyên mô hình khi tăng trượt giá. Xem meta.csv và meta_folds.csv. Mục tiêu 20 phiên khác với lợi nhuận thực của vị thế và mục tiêu tăng 2% sau 5 phiên.
- P33 HMM Gaussian hai trạng thái, lợi nhuận ngày VN30 có kỳ vọng giả định bằng 0 và phương sai khác nhau. Dùng 504 phiên trước, 15 vòng EM, ước lượng lại mỗi 63 phiên. Tín hiệu trong regimes.csv chỉ lọc đến cuối phiên hiện tại. Bước tính lùi của EM chỉ dùng bên trong tập huấn luyện. Không tự ép bán khi trạng thái thay đổi.

## P34

- paired.csv dùng chênh lệch lợi nhuận ngày trên cùng lịch, lấy mẫu theo khối tròn 20, 60, 120 phiên, 2.000 lần. Đọc đồng thời strategy và reference. lo, hi là khoảng 95% riêng, joint_lo, joint_hi là khoảng đồng thời trong từng nhóm ngày khởi tạo. Không hiệu chỉnh toàn bộ các nghiên cứu từng làm.
- monte_carlo.csv mô phỏng 2.000 đường dài 250 phiên cho mỗi độ dài khối 20 và 60. loss là tần suất kết thúc lỗ, draw20 là tần suất giảm ít nhất 20% từ đỉnh và dd95 là phân vị 95% mức sụt giảm tối đa. Dùng lợi nhuận ròng đã quan sát. Phương pháp này không tái tạo lô và khớp lệnh trên từng đường giả lập.
- restarts.csv chạy lại từ tiền mặt ban đầu mỗi 63 phiên, từng cửa sổ gồm 251 mốc NAV và 250 khoảng lợi nhuận, vẫn dùng lịch sử trước mốc để tính tín hiệu. Năm phương án, hai mức vốn và hai mức chi phí. Các cửa sổ chồng lấn, không phải các lần thử độc lập. restart_summary.csv tổng hợp theo cùng lịch, gồm số lần vượt VN30 và P24.
- Giai đoạn đã được xem trong các vòng nghiên cứu trước. Không có dữ liệu tương lai độc lập trong báo cáo này. Không dùng kết quả để tự động thay mô hình hoặc suy ra lợi nhuận đảm bảo.
