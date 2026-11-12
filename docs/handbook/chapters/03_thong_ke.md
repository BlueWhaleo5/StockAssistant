# Chương 3. Lợi nhuận, rủi ro và thống kê cần thiết

Không cần là nhà thống kê mới làm được định lượng, nhưng phải nắm chắc một số ít công cụ và, quan trọng hơn, biết **khi nào chúng nói dối**. Chương này dùng dữ liệu VN30 thật để minh hoạ.

## 3.1 Lợi nhuận đơn và lợi nhuận log

:::cong-thuc
<div class="f">Lợi nhuận đơn: r = P<sub>1</sub> / P<sub>0</sub> − 1 &nbsp;&nbsp;·&nbsp;&nbsp; Lợi nhuận log: ℓ = ln(P<sub>1</sub> / P<sub>0</sub>) = ln(1 + r)</div>
<div class="f">Gộp nhiều kỳ: 1 + R = ∏(1 + r<sub>t</sub>) &nbsp;&nbsp;·&nbsp;&nbsp; L = Σ ℓ<sub>t</sub></div>
:::

- Lợi nhuận đơn **cộng được giữa các mã** trong cùng một kỳ: lợi nhuận danh mục = trung bình có trọng số lợi nhuận các mã.
- Lợi nhuận log **cộng được theo thời gian**: tổng log-return của VN30 từ 2018 đến nay là 0,6205, và e<sup>0,6205</sup> − 1 = 86,0%, đúng bằng tổng lợi nhuận tính trực tiếp (Bài 3.4).
- **Tăng 50% rồi giảm 50% không về hoà mà lỗ 25%**: 1,5 × 0,5 = 0,75. Biến động làm giảm lợi nhuận kép. Gần đúng: lợi nhuận kép mỗi kỳ ≈ lợi nhuận trung bình − phương sai / 2. Đây là lý do chiến lược biến động mạnh có thể lãi "trung bình" nhưng lỗ thật.

## 3.2 Năm hoá

Thị trường Việt Nam có khoảng 250 phiên mỗi năm; dự án dùng 250 (`TRADING_DAYS` trong `src/backtest/run.py`). Tài liệu quốc tế hay dùng 252.

:::cong-thuc
<div class="f">μ<sub>năm</sub> ≈ 250 · μ<sub>ngày</sub> &nbsp;&nbsp;·&nbsp;&nbsp; σ<sub>năm</sub> ≈ √250 · σ<sub>ngày</sub> &nbsp;&nbsp;·&nbsp;&nbsp; CAGR = (1 + R<sub>tổng</sub>)<sup>1/số năm</sup> − 1</div>
:::

Độ biến động nhân với **căn** số phiên vì giả định lợi nhuận các ngày độc lập: phương sai cộng dồn tuyến tính, nên độ lệch chuẩn tăng theo căn bậc hai. Khi lợi nhuận có tự tương quan, công thức này sai. Đây là gốc của lỗi t-stat ở mục 3.6.

## 3.3 Thước đo hiệu quả và rủi ro

| Thước đo | Công thức | Đọc thế nào |
|---|---|---|
| Sharpe | (μ − r<sub>f</sub>) / σ, năm hoá × √250 | Lợi nhuận trên mỗi đơn vị biến động. Trên 1 là tốt với danh mục cổ phiếu; trên 2 trong backtest thì nghi ngờ trước, mừng sau |
| Sortino | (μ − r<sub>f</sub>) / σ<sub>giảm</sub> | Như Sharpe nhưng chỉ phạt biến động chiều giảm |
| Max drawdown (MaxDD) | min<sub>t</sub> (P<sub>t</sub> / max<sub>s≤t</sub> P<sub>s</sub> − 1) | Mức lỗ lớn nhất từ đỉnh xuống đáy. Đây là thước đo "có ngủ được không" |
| Calmar | CAGR / MaxDD | Lợi nhuận năm trên mỗi phần trăm sụt giảm |
| Tỷ lệ thắng | Số lệnh lãi / tổng lệnh | Vô nghĩa nếu không đi kèm độ lớn lãi/lỗ |
| Mức có tiền trong thị trường (exposure) | Tỷ lệ phiên có giữ mã | Cần để so công bằng với mua giữ |

Áp vào VN30 từ 02/01/2018 đến 06/11/2026 (kết quả Bài 3.4):

| Tổng | CAGR | Độ biến động năm | Sharpe (r<sub>f</sub> = 0) | MaxDD |
|---|---|---|---|---|
| +86,0% | 7,3% | 20,8% | 0,44 | −48,1% (đỉnh 09/04/2018 → đáy 31/03/2020) |

{{fig:vn30_drawdown|<b>Hình 3.1.</b> Sụt giảm của VN30 so với đỉnh gần nhất. Mua giữ chỉ số nghĩa là chấp nhận mất gần một nửa giá trị trong 2 năm, rồi chờ thêm hơn 1 năm mới về lại đỉnh cũ.}}

:::luu-y
Sharpe trong dự án tính với lãi suất phi rủi ro bằng 0, và tiền mặt khi đứng ngoài thị trường không được tính lãi. Cả hai giả định đều đơn giản hoá. Với tiền gửi khoảng vài phần trăm mỗi năm, một chiến lược đứng ngoài thị trường một nửa thời gian thực tế còn được thêm một ít lãi tiền gửi.
:::

## 3.4 Đuôi dày: thị trường không có phân phối chuẩn

Nếu lợi nhuận ngày của VN30 có phân phối chuẩn, số phiên lệch quá 4 độ lệch chuẩn trong 8,8 năm chỉ khoảng **0,14** phiên, tức gần như không bao giờ xảy ra. Thực tế có **12 phiên**. Độ nhọn dư (excess kurtosis) là 4,2, trong khi phân phối chuẩn bằng 0.

Hệ quả:
- Các thước đo rủi ro giả định phân phối chuẩn (ví dụ VaR tham số) **đánh giá thấp** khả năng sập mạnh.
- Nên nhìn thêm MaxDD, các năm tệ nhất (2018, 2022), và kịch bản lịch sử thay vì chỉ nhìn độ lệch chuẩn.
- Thống kê dựa trên trung bình bị vài ngày cực đoan kéo lệch. Đây là một lý do dùng **thứ hạng** (mục 3.5).

## 3.5 Tương quan Pearson và Spearman

- **Pearson** đo quan hệ tuyến tính, nhạy với điểm ngoại lai: một mã tăng 40% trong một kỳ có thể chi phối cả hệ số.
- **Spearman** là Pearson tính trên **thứ hạng**: không quan tâm khoảng cách, chỉ quan tâm thứ tự. Bền với ngoại lai, bắt được quan hệ đơn điệu không tuyến tính.

Trong định lượng mặt cắt ngang (so các mã với nhau), thước đo chuẩn là **IC (Information Coefficient)**: tương quan giữa điểm dự đoán hôm nay và lợi nhuận tương lai **của các mã trong cùng một ngày**. Khi dùng Spearman, ta gọi là **RankIC**. Mỗi ngày cho một con số; chuỗi các con số đó là đối tượng để thống kê.

:::cong-thuc RankIC của ngày t
<div class="f">RankIC<sub>t</sub> = corr( rank(điểm<sub>i,t</sub>), rank(lợi nhuận<sub>i, t→t+h</sub>) ) trên mọi mã i có trong ngày t</div>
:::

:::du-an
`daily_rank_ic` trong `src/research/analysis.py` tính RankIC theo ngày theo cách vector hoá: chuẩn hoá thứ hạng trong từng ngày rồi lấy tổng tích. Hàm bỏ những ngày có dưới 10 mã để tránh tương quan vô nghĩa.
:::

## 3.6 t-stat và cái bẫy của mẫu chồng lấn

Muốn biết RankIC trung bình 0,04 là thật hay may, ta tính t-stat:

:::cong-thuc
<div class="f">t = trung bình / độ lệch chuẩn × √N</div>

|t| ≥ 2 tương ứng khoảng 95% tin cậy **cho một phép thử duy nhất**. Với yếu tố mới công bố, Harvey, Liu và Zhu (2016) đề nghị ngưỡng t ≥ 3 vì ngành đã thử quá nhiều yếu tố.
:::

**Cái bẫy:** RankIC ngày t dùng lợi nhuận 20 phiên tới. RankIC ngày t+1 dùng lợi nhuận gần như trùng 19/20 phiên. Hai con số gần như là một, nhưng công thức coi chúng là hai quan sát độc lập. Kết quả: N bị đếm gấp khoảng h lần, và t bị thổi phồng khoảng √h lần.

Ví dụ thật với yếu tố `low_vol`, giữ 20 phiên, giai đoạn ngoài mẫu (Bài 5.1):

| Cách tính | Số mẫu | t-stat |
|---|---|---|
| Ngây thơ: mọi ngày | khoảng 1.400 | **+8,5** |
| Đúng: mỗi 20 phiên lấy một ngày (không chồng lấn) | 70 | **+2,0** |

Từ "chắc chắn tuyệt đối" xuống "vừa chạm ngưỡng". Dự án luôn báo t trên **mẫu không chồng lấn** (`ic_summary` trong `src/research/analysis.py`).

:::bai-hoc
Mỗi khi thấy t-stat rất lớn, hãy hỏi: các quan sát có thật sự độc lập không? Lợi nhuận chồng lấn, các mã cùng ngành biến động cùng nhau, nhiều ngày cùng một chế độ thị trường: tất cả đều làm "số quan sát hiệu dụng" nhỏ hơn số dòng dữ liệu rất nhiều.
:::

## 3.7 Đa kiểm định và Deflated Sharpe

Thử một chiến lược ngẫu nhiên: 5% khả năng nó "đạt" t ≥ 2 nhờ may. Thử 20 chiến lược: 1 − 0,95<sup>20</sup> = **64%** khả năng có ít nhất một cái đạt. Thử 100: **99,4%**. Ai thử đủ nhiều cũng sẽ "tìm thấy" chiến lược tốt.

Bailey và López de Prado (2014) đưa ra **Deflated Sharpe Ratio (DSR)**: xác suất Sharpe thật của chiến lược vượt mức Sharpe lớn nhất mà N lần thử **thuần may mắn** sẽ tạo ra. Ba thành phần:

1. **Mức "may mắn" kỳ vọng.** Sharpe lớn nhất trong N lần thử vô dụng tăng theo khoảng √(2 ln N) lần độ phân tán Sharpe giữa các lần thử.
2. **Độ dài chuỗi.** Chuỗi lợi nhuận càng dài, Sharpe ước lượng càng chính xác.
3. **Hình dạng phân phối.** Độ lệch âm và đuôi dày làm Sharpe kém tin cậy hơn.

:::cong-thuc
<div class="f">SR<sub>0</sub> = σ<sub>SR</sub> · [ (1 − γ) Φ<sup>−1</sup>(1 − 1/N) + γ Φ<sup>−1</sup>(1 − 1/(N·e)) ], γ ≈ 0,5772</div>
<div class="f">DSR = Φ( (SR − SR<sub>0</sub>) · √(T − 1) / √(1 − g<sub>3</sub>·SR + (g<sub>4</sub> − 1)/4 · SR²) )</div>

SR, SR<sub>0</sub> tính theo ngày; T là số phiên; g<sub>3</sub>, g<sub>4</sub> là độ lệch và độ nhọn của lợi nhuận ngày; Φ là hàm phân phối chuẩn. Tiêu chí của dự án: DSR ≥ 0,95.
:::

{{fig:dsr|<b>Hình 3.2.</b> Cùng một chuỗi lợi nhuận (danh mục `model_10`, k = 5, R = 10, đệm 2, vốn 10 triệu, Sharpe năm hoá 1,05), Deflated Sharpe giảm dần khi số cấu hình đã thử tăng. Nếu chỉ thử một cấu hình, kết quả rất đáng tin (0,99). Sau 270 lần thử như nghiên cứu đã làm, chỉ còn 0,37 (Bài 9.4).}}

:::du-an
- `deflated_sharpe` trong `src/research/portfolio.py` cài đặt đúng công thức trên.
- Nghiên cứu đếm tổng cộng khoảng 306–354 lần thử giao dịch. Deflated Sharpe cao nhất chỉ 0,46, nên **không cấu hình nào đạt chuẩn**, dù nhiều cấu hình lãi gấp ba VN30.
- Đây là lý do dự án không chuyển sang tiền thật ngay, mà chạy tiền ảo: dữ liệu mới là cách duy nhất để "trả nợ" số lần đã thử.
:::

## 3.8 Danh mục ngẫu nhiên làm mốc

So với mua giữ VN30 thôi là chưa đủ. Một danh mục 5 mã đổi mỗi 10 phiên khác VN30 ở rất nhiều điểm: số mã, tỷ trọng, nhóm mã vừa và nhỏ, chi phí, lớp rủi ro. Muốn biết **tín hiệu** đóng góp bao nhiêu, phải giữ nguyên mọi thứ khác và chỉ thay tín hiệu bằng **điểm ngẫu nhiên**.

Kết quả trong dự án (ngoài mẫu, vốn 10 triệu, chỉ lô chẵn, k = 5, R = 10, đệm 2, VN30 > MA200):

| Tín hiệu | Tổng lợi nhuận |
|---|---|
| `model_10` | +154,6% |
| Điểm ngẫu nhiên, 10 lần chạy | trung vị +10,9% (từ −27,0% đến +50,2%) |
| VN30 mua giữ (tham khảo, số của nghiên cứu đến 02/11/2026) | +51,3% |

Khoảng −27% đến +50% của danh mục ngẫu nhiên cho thấy **may rủi của riêng cơ chế danh mục lớn đến mức nào**. Một chiến lược "lãi 40%" hoàn toàn có thể chỉ là một lần chạy ngẫu nhiên may mắn.

:::phong-van
"Backtest của bạn có Sharpe 2,5. Bạn nghi ngờ điều gì đầu tiên?" Câu trả lời tốt liệt kê có thứ tự:
1. rò rỉ dữ liệu (đặc trưng dùng tương lai, nhãn lẫn vào đặc trưng);
2. chi phí và khả năng khớp lệnh bị đánh giá thấp;
3. sai lệch sống sót;
4. đa kiểm định (đã thử bao nhiêu cấu hình);
5. lợi nhuận tập trung vào vài giai đoạn hoặc vài lệnh;
6. t-stat tính trên mẫu chồng lấn.

Sau đó nói cách kiểm tra từng điểm.
:::

## 3.9 Bài tập chương 3

:::bai-tap
**Bài 3.1.** Một mã tăng 50% rồi giảm 50%. Tính lợi nhuận tổng, trung bình cộng và trung bình nhân mỗi kỳ. Vì sao hai loại trung bình khác nhau, và loại nào quyết định tài sản của bạn?

**Bài 3.2.** Lợi nhuận ngày trung bình 0,05%, độ lệch chuẩn 1,5%. Năm hoá lợi nhuận, độ biến động và Sharpe (r<sub>f</sub> = 0) với 250 phiên.

**Bài 3.3.** Một yếu tố có RankIC trung bình 0,04, độ lệch chuẩn của RankIC ngày là 0,15, đo trên 1.400 ngày với nhãn 10 phiên. Tính t-stat ngây thơ và t-stat trên mẫu không chồng lấn.

**Bài 3.4 [code].** Chạy `bt03_rui_ro_vn30.py`. Mở rộng script để tính thêm Sortino, Calmar và lợi nhuận từng năm của VN30. Năm nào tệ nhất?

**Bài 3.5.** Bạn thử 100 chiến lược hoàn toàn vô dụng, mỗi cái có 5% khả năng "đạt" t ≥ 2 nhờ may. Kỳ vọng có bao nhiêu chiến lược đạt? Xác suất có ít nhất một chiến lược đạt là bao nhiêu?

**Bài 3.6.** Đọc `deflated_sharpe` trong `src/research/portfolio.py`. Giải thích bằng lời từng dòng. Vì sao lợi nhuận có độ lệch âm (hay lỗ lớn đột ngột) làm Deflated Sharpe giảm?
:::
