# Phụ lục D. Tài liệu đọc thêm

Danh sách dưới đây được chọn để học theo thứ tự ưu tiên. Mỗi mục ghi phần nên đọc trước và chương tương ứng trong tài liệu này.

## Sách

| Sách | Vì sao nên đọc | Liên quan |
|---|---|---|
| Marcos López de Prado, *Advances in Financial Machine Learning* (2018) | Nhãn, khoảng đệm (purging, embargo), overfitting backtest, Deflated Sharpe. Nếu chỉ đọc một cuốn, hãy đọc cuốn này | Chương 3, 6, 7 |
| Stefan Jansen, *Machine Learning for Algorithmic Trading*, ấn bản 2 (2020) | Thực hành Python từ đầu đến cuối: yếu tố, Alphalens, LightGBM, backtest | Chương 5, 8 |
| Richard Grinold và Ronald Kahn, *Active Portfolio Management* (1999) | Định luật cơ bản, IC, IR, xây danh mục | Chương 9 |
| Ernest Chan, *Quantitative Trading* (ấn bản 2, 2021) | Góc nhìn trader cá nhân: chi phí, quy mô vốn, vận hành | Chương 2, 10 |
| Robert Carver, *Systematic Trading* (2015) | Thiết kế hệ thống giao dịch có kỷ luật, quản lý rủi ro, chống overfitting | Chương 7, 9 |
| Antti Ilmanen, *Expected Returns* (2011) | Tổng quan các nguồn lợi nhuận và bằng chứng thực nghiệm | Chương 5 |
| Nassim Nicholas Taleb, *Fooled by Randomness* (2001) | Trực giác về may mắn và đuôi dày | Chương 3 |

## Bài báo

| Bài | Nội dung | Liên quan |
|---|---|---|
| Jegadeesh và Titman (1993), *Returns to Buying Winners and Selling Losers* | Quán tính giá | `mom_12_1`, `mom_6_1` |
| Jegadeesh (1990), *Evidence of Predictable Behavior of Security Returns* | Đảo chiều ngắn hạn | `rev_1w`, `rev_1m` |
| Amihud (2002), *Illiquidity and Stock Returns* | Thước đo kém thanh khoản | `amihud` |
| Ang, Hodrick, Xing và Zhang (2006), *The Cross-Section of Volatility and Expected Returns* | Biến động thấp | `low_vol` |
| Bali, Cakici và Whitelaw (2011), *Maxing Out* | Mã kiểu "xổ số" | `max_rev` |
| George và Hwang (2004), *The 52-Week High and Momentum Investing* | Gần đỉnh 52 tuần | `high_52w` |
| Harvey, Liu và Zhu (2016), *… and the Cross-Section of Expected Returns* | Đa kiểm định trong nghiên cứu yếu tố; ngưỡng t ≥ 3 | Chương 3 |
| Lo (2002), *The Statistics of Sharpe Ratios* | Sai số của Sharpe, tự tương quan | Chương 3 |
| Bailey và López de Prado (2014), *The Deflated Sharpe Ratio* | Điều chỉnh Sharpe cho số lần thử | Chương 3, 9 |
| Bailey, Borwein, López de Prado và Zhu (2017), *The Probability of Backtest Overfitting* | Đo xác suất overfit (PBO) | Chương 7 |
| Clarke, de Silva và Thorley (2002), *Portfolio Constraints and the Fundamental Law of Active Management* | Hệ số chuyển giao (TC) | Chương 9 |
| Gu, Kelly và Xiu (2020), *Empirical Asset Pricing via Machine Learning* | So sánh mô hình học máy cho dự báo lợi nhuận | Chương 8 |

## Dự án mã nguồn mở

| Dự án | Học được gì | Liên quan |
|---|---|---|
| Microsoft Qlib | Nhãn CSRankNorm, bộ đặc trưng Alpha158, chiến lược TopkDropout, quy trình nghiên cứu đầy đủ | Chương 6, 8, 9; dự án P8 |
| Alphalens (bản `alphalens-reloaded`) | Chuẩn trình bày phân tích yếu tố: IC, nhóm, vòng quay | Chương 5 |
| Tài liệu của Numerai | Chấm điểm theo tương quan thứ hạng, trung hoà yếu tố, chống overfitting | Chương 5, 8 |
| QuantConnect LEAN, zipline-reloaded, vectorbt | Các bộ backtest khác để đối chiếu cách mô phỏng | Chương 7 |
| Tài liệu LightGBM | Ý nghĩa từng tham số, dừng sớm, xử lý giá trị thiếu | Chương 8 |
| Tài liệu Apache Airflow | DAG, `trigger_rule`, `skip_on_exit_code`, LocalExecutor | Chương 15 |
| Tài liệu MLflow | Tracking, experiment, run, artifact | Chương 15 |
| Tài liệu Docker và Compose | Dockerfile nhiều giai đoạn, bảo mật container, `cap_drop` | Chương 15 |

## Kỹ thuật dữ liệu và hệ thống

- Martin Kleppmann, *Designing Data-Intensive Applications*: độ tin cậy, lưu trữ, xử lý dữ liệu; nền tảng để hiểu vì sao tính idempotent và chạy lại an toàn quan trọng.
- Joe Reis và Matt Housley, *Fundamentals of Data Engineering*: vòng đời kỹ thuật dữ liệu và các lựa chọn công cụ.
- Tài liệu về hàm cửa sổ (window function) của SQLite và PostgreSQL: nền của các truy vấn trong `src/storage/sql/`.

## Nguồn về thị trường Việt Nam

- Quy chế giao dịch của Sở Giao dịch Chứng khoán TP.HCM (HOSE): giờ giao dịch, biên độ, bước giá, lô. Luôn đọc bản mới nhất.
- Văn bản của Ủy ban Chứng khoán Nhà nước về thanh toán, thuế và các thay đổi sắp áp dụng.
- Biểu phí của công ty chứng khoán bạn dùng: phí thật quyết định cấu hình `costs` trong `settings.yaml`.
