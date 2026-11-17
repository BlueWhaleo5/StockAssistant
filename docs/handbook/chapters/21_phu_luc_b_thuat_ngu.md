# Phụ lục B. Thuật ngữ Anh–Việt

| Tiếng Việt trong tài liệu | Tiếng Anh | Nghĩa ngắn gọn |
|---|---|---|
| Lợi nhuận, lợi suất | Return | Mức thay đổi giá trị trong một kỳ |
| Lợi nhuận log | Log return | ln(P<sub>1</sub>/P<sub>0</sub>); cộng được theo thời gian |
| Lợi nhuận kép năm | CAGR | Tăng trưởng đều mỗi năm tương đương |
| Độ biến động | Volatility | Độ lệch chuẩn của lợi nhuận |
| Sụt giảm lớn nhất | Maximum drawdown (MaxDD) | Mức lỗ lớn nhất từ đỉnh xuống đáy |
| Tỷ lệ Sharpe | Sharpe ratio | Lợi nhuận vượt lãi suất phi rủi ro / độ biến động |
| Deflated Sharpe | Deflated Sharpe Ratio (DSR) | Xác suất Sharpe thật vượt mức "may mắn" sau N lần thử |
| Đa kiểm định | Multiple testing | Thử nhiều giả thuyết làm tăng khả năng "tìm thấy" kết quả giả |
| Đuôi dày | Fat tails | Biến cố cực đoan xảy ra thường hơn phân phối chuẩn |
| Độ nhọn dư | Excess kurtosis | Độ nhọn trừ 3; phân phối chuẩn bằng 0 |
| Mặt cắt ngang | Cross-sectional | So các mã với nhau trong cùng một ngày |
| Chuỗi thời gian | Time series | Theo dõi một đối tượng qua thời gian |
| Yếu tố | Factor | Con số cho mỗi mã mỗi ngày, kỳ vọng dự báo lợi nhuận tương đối |
| Đặc trưng | Feature | Đầu vào của mô hình |
| Nhãn | Label, target | Đáp án mô hình học để dự báo |
| Nhãn xếp hạng | Rank label (CSRankNorm) | Thứ hạng phần trăm của lợi nhuận tương lai trong ngày |
| Hệ số thông tin | Information coefficient (IC) | Tương quan giữa dự báo và lợi nhuận thực tế |
| RankIC | Rank IC | IC tính bằng tương quan thứ hạng (Spearman) |
| Tỷ lệ thông tin | Information ratio (IR) | Lợi nhuận vượt mốc / độ lệch của phần vượt |
| Độ rộng | Breadth (BR) | Số lần đặt cược độc lập mỗi năm (định luật cơ bản) |
| Độ rộng thị trường | Market breadth | Tỷ lệ mã nằm trên đường trung bình của chúng |
| Hệ số chuyển giao | Transfer coefficient (TC) | Mức danh mục thực tế phản ánh được tín hiệu |
| Quán tính giá | Momentum | Mã tăng mạnh gần đây có xu hướng tăng tiếp |
| Đảo chiều ngắn hạn | Short-term reversal | Mã tăng mạnh vài ngày có xu hướng giảm lại |
| Biến động thấp | Low volatility anomaly | Mã ít biến động có lợi nhuận điều chỉnh rủi ro tốt hơn |
| Kém thanh khoản Amihud | Amihud illiquidity | \|lợi nhuận\| / giá trị giao dịch |
| Rò rỉ dữ liệu | Data leakage | Mô hình tiếp cận thông tin không thể có lúc ra quyết định |
| Thiên lệch nhìn trước | Look-ahead bias | Dùng thông tin tương lai trong mô phỏng |
| Sai lệch sống sót | Survivorship bias | Chỉ có dữ liệu của những mã còn tồn tại |
| Đúng thời điểm | Point-in-time | Giá trị gắn với ngày t là giá trị đã biết vào ngày t |
| Trong mẫu, ngoài mẫu | In-sample, out-of-sample | Dữ liệu để chọn; dữ liệu để kiểm tra |
| Walk-forward | Walk-forward validation | Train quá khứ, kiểm tra kỳ kế tiếp, trượt lên và lặp lại |
| Khoảng đệm | Gap, purging, embargo | Khoảng bỏ giữa train và test để nhãn không chồng lấn |
| Dừng sớm | Early stopping | Ngừng thêm cây khi kết quả trên dữ liệu kiểm định không cải thiện |
| Tăng cường gradient | Gradient boosting | Tổng nhiều cây nhỏ, cây sau sửa sai cây trước |
| Bỏ bớt để đo | Ablation | Bỏ một thành phần rồi train lại để đo đóng góp của nó |
| Mức quan trọng đặc trưng | Feature importance | Mức mô hình dùng một đặc trưng khi chia nhánh |
| Trượt giá | Slippage | Chênh lệch giữa giá giả định và giá khớp thật |
| Tác động giá | Market impact | Giá bị đẩy đi do chính lệnh của bạn |
| Vòng quay | Turnover | Giá trị mua (hoặc bán) / giá trị danh mục, mỗi năm |
| Chi phí thực thi | Implementation shortfall | Chênh lệch giữa kết quả mô phỏng và kết quả thực hiện |
| Xét lại, tái cân bằng | Rebalance | Định kỳ điều chỉnh danh mục theo tín hiệu mới |
| Vùng đệm | Buffer | Giữ mã cũ nếu còn trong top k × hệ số đệm |
| Lớp rủi ro | Risk overlay | Quy tắc đứng ngoài thị trường khi tín hiệu chung xấu |
| Chọn thời điểm thị trường | Market timing | Quyết định khi nào có tiền trong thị trường |
| Chỉ mua | Long-only | Không bán khống |
| Tiền ảo | Paper trading | Giao dịch giả lập trên dữ liệu thời gian thực |
| Danh mục bóng | Shadow portfolio | Danh mục ảo chạy song song để thử biến thể mà không đụng cấu hình chính |
| Sức chứa | Capacity | Số vốn tối đa trước khi chi phí ăn hết lợi thế |
| Lô chẵn, lô lẻ | Round lot, odd lot | Bội số 100 cổ phiếu; 1–99 cổ phiếu |
| Giá tham chiếu | Reference price | Mốc tính trần/sàn của phiên |
| Trần, sàn | Upper limit, lower limit | Giá cao nhất, thấp nhất được phép trong phiên |
| Ngày không hưởng quyền | Ex-date | Ngày giá được điều chỉnh do cổ tức hoặc tách cổ phiếu |
| Chạy lại cho cùng kết quả | Idempotent | Chạy nhiều lần không đổi kết quả |
| So theo cặp | Paired comparison | So hai cấu hình trên cùng một mô hình hay mẫu để triệt phần nhiễu chung |
| Kiểm định dấu | Sign test | Kiểm định chỉ dựa vào dấu chênh lệch của từng cặp (hơn hay kém) |
| Đầu trên bảng xếp hạng | Top tail | Các mã điểm cao nhất, nơi danh mục chỉ mua thật sự đầu tư |
| Chỉ số ổn định phân phối | Population stability index (PSI) | Đo độ lệch phân phối của một đặc trưng so với lúc train |
| Điều phối | Orchestration | Lập lịch, thử lại và theo dõi các bước của pipeline |
| Đồ thị tác vụ không vòng | Directed acyclic graph (DAG) | Tập các tác vụ có thứ tự phụ thuộc, không có vòng |
| Tích hợp liên tục | Continuous integration (CI) | Tự động chạy kiểm tra mỗi lần đẩy code |
| Container | Container | Môi trường chạy cô lập chứa mã và thư viện cần thiết |
| Theo dõi thí nghiệm | Experiment tracking | Lưu tham số, số liệu, kết quả và phiên bản mã của từng lần chạy |
| Không làm gì | No-op | Lời gọi hợp lệ nhưng không có tác dụng, dùng làm mặc định an toàn |
| Dấu vân tay | Fingerprint, hash | Mã băm của file, dùng để chứng minh file không đổi |
