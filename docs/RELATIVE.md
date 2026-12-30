# P35–P40 · Hiệu quả so với VN30 và giới hạn vốn

## Chạy lại trên máy

Dùng môi trường và dữ liệu HOSE của [P24](TRIALS.md), có giá mở cửa và đóng cửa trong data/raw/VN30.parquet. Thư mục đối chứng cần nav.csv của P23–P28 gồm commit và cost cho cả hai mức vốn. Dùng thư mục đầu ra mới.

```powershell
python -m src.research.benchmark_relative --data data --reference reports/trials/HOSE_20261030 --output reports/relative/HOSE_20261030
streamlit run dashboard/app.py
```

Để chỉ xem kết quả, chép reports/relative và reports/independent từ gói riêng vào bản sao sạch của dự án rồi mở tab Nghiên cứu. Dữ liệu riêng và khóa P40 nằm ngoài Git. Không ghi đè sổ cũ. Chạy kiểm thử bằng `python -m pytest tests/test_relative.py`.

Mã kiểm tra dấu vân tay đến 30/10/2026, huấn luyện lại và đối chiếu bốn đường NAV P24. Nếu dữ liệu lịch sử thay đổi, tạo đợt nghiên cứu riêng có đối chứng tương ứng. Hệ thống dùng giá điều chỉnh và thanh khoản ước lượng từ khối lượng quá khứ, thiếu hàng đợi và khối lượng đấu giá mở cửa thực tế. Giá điều chỉnh có thể làm sai số lượng lô mua được tại thời điểm lịch sử. Danh sách cổ phiếu theo sàn là ước lượng. Không bật giao dịch thật.

## Giao thức

Mỗi cấu hình dùng tiền mặt ban đầu 2 triệu đồng cho một mã (k1) hoặc 10 triệu cho tối đa năm mã (k5). Đối chứng commit dùng Ridge H60 hoặc Ensemble H60 tương ứng. Tín hiệu sau đóng cửa, khớp mô phỏng từ phiên kế tiếp. H60 là kỳ dự báo, thời gian giữ phụ thuộc quy tắc P24. Phí 0,15% và trượt giá 0,10% mỗi chiều, thuế bán 0,10%. stress.csv cộng thêm 0 hoặc 20 điểm cơ bản mỗi chiều và chạy lại lệnh từ đầu. Các mức này là giả định nghiên cứu.

| Nhánh | Phương pháp |
|---|---|
| P35 absolute, relative, beat | Ridge đa đầu ra. Lợi nhuận ròng cổ phiếu từ mở cửa t+1 đến t+61, chênh lệch với VN30 cùng hai mốc, và nhãn 0/1 khi chênh lệch dương. Hai mục tiêu liên tục giới hạn trong ±50%. beat là điểm xếp hạng chưa hiệu chỉnh xác suất. Huấn luyện ba năm, kiểm tra sáu tháng, cách ly 61 phiên. folds.csv ghi lần thoát cuối của mỗi tập huấn luyện. |
| P36 wide, fit, unit | Khi có nhu cầu mua, wide ưu tiên thứ hạng trong 15 mã chưa nắm giữ. fit tối đa tỷ phần ngân sách mua được theo lô 100 trừ 0,05 cho mỗi bậc sau hạng nhất, chọn lần lượt từng vị trí. Dự phòng giá tăng 7% và phí, chỉ dùng tiền sẵn có hoặc đến hạn trước lúc mua. unit thử bước một cổ phiếu với tập ứng viên gốc để đo ảnh hưởng làm tròn, không mô phỏng sổ lô lẻ thực. |
| P37 neutral, half | Hồi quy thứ hạng từng phiên lên beta 126 phiên (ít nhất 90), biến động, lợi nhuận và giá trị giao dịch 20 phiên. Dùng phần dư hoặc phối hợp 50% với điểm gốc. Trung hòa tuyến tính ở điểm số không đảm bảo danh mục chỉ mua có beta bằng 0. |
| P38 dynamic | Xét lại mỗi 21 phiên. Theo dõi chênh lệch H60 của 15 mã đầu cho Ridge, Ensemble, relative, beat và neutral theo đối chứng. Trễ 61 phiên, lấy trung bình 252 phiên với ít nhất 126 quan sát. Chỉ đổi khi điểm tốt nhất hơn mô hình hiện hành trên 0,5 điểm phần trăm. |
| P39 guard | Tạm dừng khi VN30 giảm ít nhất 8% từ đỉnh 60 phiên hoặc biến động 20 phiên quy năm đạt 25%. Bán theo giới hạn thực thi. Chỉ mở lại khi hai chỉ tiêu thấp hơn 5% và 20%. combined dùng dynamic, fit và guard. |
| P40 | Đối chiếu sổ cũ rồi khóa riêng 8 cấu hình ở mỗi mức vốn. Chỉ đánh giá trên dữ liệu phát sinh sau mốc khóa. |

## Đọc kết quả

- results.csv ghi tỷ lệ dạng thập phân. es95 là lợi nhuận bình quân của 5% phiên xấu nhất. market_intercept_annual là hệ số chặn hồi quy một nhân tố theo ngày nhân 250, giả sử lãi suất phi rủi ro bằng 0. shock_worst_dd giả định giữ nguyên lượng cổ phiếu khi tất cả giảm 7% mỗi phiên trong ba phiên. Đây là kịch bản giả định.
- linked.csv dùng giá trị cổ phiếu cuối phiên trước cho biến động qua đêm, giá trị sau khớp mở cửa cho biến động trong phiên. allocation đo tác động phân bổ so với đầu tư toàn bộ vào chỉ số. selection là phần còn lại trước phí, gồm cả rủi ro riêng của mã. cost gồm phí, thuế và trượt giá. Nhân từng đóng góp ngày với NAV đầu ngày đã chuẩn hóa và tỷ số VN30 cuối kỳ trên VN30 cuối ngày. Tổng ba phần bằng lợi nhuận lũy kế trừ VN30.
- window_summary.csv tổng hợp 19 lần bắt đầu bằng tiền mặt, cách nhau 63 phiên, mỗi lần 250 khoảng lợi nhuận. Các khoảng chồng lấn. median_delta là trung vị chênh lệch theo cặp. capital.csv thử nhiều mức vốn. lot_divergence.csv ghi kế hoạch đầu tiên khác nhau trong từng cặp vốn của fit. Giá trong bảng này theo nghìn đồng, tiền theo đồng.
- paired.csv so sánh lợi nhuận ngày với VN30 hoặc P24 cùng quy mô. Khoảng đồng thời joint_lo và joint_hi dùng từng nhóm đối chứng và độ dài khối 20, 60, 120 phiên, loại unit. Lịch sử đã được dùng để phát triển nhiều vòng. Không diễn giải kết quả chọn sau khi xem dữ liệu như kiểm định độc lập.

## P40 · Theo dõi sau khóa

Sổ P28 ngày 29/12/2026 không có vị thế hay lệnh chờ. Chỉ xác nhận phiên 30/12 cho các sổ cũ bằng giá VN30 từ KBS và VCI sau kiểm tra năm giá đóng cửa liền trước. Khối lượng hai nguồn khác nhau. Không sử dụng khối lượng này để mô phỏng lệnh. Mốc mới là cuối phiên 30/12, bắt đầu bằng tiền mặt. 16 sổ gồm commit, relative, beat, fit, neutral, dynamic, guard và combined ở hai quy mô.

Dùng seal.json gốc trong gói riêng và đúng phiên bản môi trường ghi trong definition. Mã khóa bao gồm toàn bộ src, cấu hình, lịch sử đầu vào và dự báo trước khóa. Trên Windows, giữ nguyên byte của seal.json khi giải nén. Thay YYYY-MM-DD bằng ngày giao dịch mới đã đủ dữ liệu, có cả lịch sử cổ phiếu đến mốc 30/12 và các phiên sau.

```powershell
python -m src.paper.independent --root reports/independent --seal 29594327509922a534d437aca669cae336a665a42393ab9f9f57f36d9865e6b0 --data data --as-of YYYY-MM-DD
```

Kiểm tra manifest, results.csv, journal.csv và fills.csv trong reports/independent/runs. Thay đổi lịch sử, mã hay phiên bản thư viện có thể làm xác minh thất bại. Giữ nguyên bản gốc và tách phiên bản nếu phải thay đổi. Từng sổ chỉ chuyển sang review sau ít nhất 60 phiên mới và 10 vị thế đóng hoàn toàn. Đây là điều kiện xem xét thủ công, không tự động nâng cấp chiến lược hay đặt lệnh.
