# Phụ lục C. Công thức tóm tắt

| Đại lượng | Công thức | Ghi chú |
|---|---|---|
| Lợi nhuận đơn | r = P<sub>1</sub> / P<sub>0</sub> − 1 | Cộng được giữa các mã trong cùng kỳ |
| Lợi nhuận log | ℓ = ln(1 + r) | Cộng được theo thời gian |
| Gộp nhiều kỳ | 1 + R = ∏(1 + r<sub>t</sub>) = exp(Σℓ<sub>t</sub>) | |
| Lợi nhuận kép xấp xỉ | g ≈ μ − σ² / 2 | Biến động làm giảm lợi nhuận kép |
| Năm hoá | μ × 250; σ × √250 | Giả định các ngày độc lập |
| CAGR | (1 + R<sub>tổng</sub>)<sup>1/số năm</sup> − 1 | |
| Sharpe | (μ − r<sub>f</sub>) / σ × √250 | Dự án dùng r<sub>f</sub> = 0 |
| Sortino | (μ − r<sub>f</sub>) / √(trung bình min(r, 0)²) × √250 | Chỉ phạt chiều giảm |
| Sụt giảm | DD<sub>t</sub> = P<sub>t</sub> / max<sub>s≤t</sub> P<sub>s</sub> − 1; MaxDD = min DD<sub>t</sub> | |
| Calmar | CAGR / \|MaxDD\| | |
| RankIC ngày t | corr(rank(điểm), rank(lợi nhuận t → t+h)) trên các mã | Spearman |
| ICIR | trung bình(IC) / độ lệch chuẩn(IC) | Độ ổn định của IC |
| t-stat | trung bình / độ lệch chuẩn × √N | N là số mẫu **không chồng lấn**: số ngày / h |
| Đa kiểm định | P(≥ 1 dương tính giả) = 1 − (1 − α)<sup>N</sup> | α = 5%, N = 20 → 64% |
| Sharpe "may mắn" | SR<sub>0</sub> = σ<sub>SR</sub> [(1 − γ)Φ<sup>−1</sup>(1 − 1/N) + γΦ<sup>−1</sup>(1 − 1/(Ne))] | γ ≈ 0,5772 |
| Deflated Sharpe | Φ((SR − SR<sub>0</sub>)√(T − 1) / √(1 − g<sub>3</sub>SR + (g<sub>4</sub> − 1)SR²/4)) | SR theo ngày; tiêu chí ≥ 0,95 |
| Định luật cơ bản | IR ≈ TC × IC × √BR | |
| Chi phí một vòng | phí mua + phí bán + thuế bán = 0,15% + 0,15% + 0,1% = 0,4% | Cấu hình dự án |
| Lực cản chi phí | chi phí/năm ≈ vòng quay/năm × chi phí một vòng | |
| Lợi nhuận nhóm sau phí | (vượt trội mỗi kỳ − vòng quay × chi phí một vòng) × 250 / h | Chỉ mua |
| Số cổ phiếu mua | ⌊ngân sách / (giá × (1 + phí + trượt giá))⌋, làm tròn xuống bội số 100 nếu lô chẵn | |
| Giá trần, sàn HOSE | tham chiếu × 1,07 (làm tròn xuống); tham chiếu × 0,93 (làm tròn lên) | Theo bước giá |
| Điều chỉnh cổ tức | Tiền: P − D. Cổ phiếu tỷ lệ a: P / (1 + a) | |
| Nhãn của dự án | open<sub>t+1+h</sub> / open<sub>t+1</sub> − 1 | Mở cửa → mở cửa |
| Nhãn xếp hạng | rank phần trăm của lợi nhuận tương lai trong ngày | `rank_label` |
| Khoảng đệm walk-forward | h + 1 phiên | Nhãn h phiên trải dài h + 1 phiên sau ngày t |
| Kelly (cược 1:1) | f* = 2p − 1 | Thường dùng một phần nhỏ của Kelly |
| Kỳ vọng max của N biến chuẩn | ≈ √(2 ln N) khi N lớn | Nền tảng của SR<sub>0</sub> |
| PSI | Σ (a<sub>i</sub> − e<sub>i</sub>) · ln(a<sub>i</sub> / e<sub>i</sub>) | a: tỉ lệ hiện tại, e: tỉ lệ lúc train trong 10 nhóm phân vị; < 0,1 ổn, > 0,25 lệch lớn |
| Kiểm định dấu hai phía | p = 2 · Σ<sub>i ≤ k</sub> C(n, i) / 2<sup>n</sup>, k = min(thắng, n − thắng) | n mô hình, so theo cặp; bài 14.1 |
| Hạng trung bình khi trùng | RANK + (số giá trị trùng − 1) / 2 | Giống `pandas.rank()` mặc định |
| Pearson trên hạng | r = (nΣxy − ΣxΣy) / √((nΣx² − (Σx)²)(nΣy² − (Σy)²)) | Cách `live_ic.sql` tính Spearman |
| Vượt trội của top q | trung bình theo ngày của (lợi nhuận mã − trung bình mọi mã cùng ngày) trên q% điểm cao nhất | q = 20% trong Chương 14 |
