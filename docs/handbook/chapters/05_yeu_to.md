# Chương 5. Yếu tố: đo "mã nào tốt hơn mã nào"

Yếu tố (factor) là một con số tính cho mỗi mã mỗi ngày, với giả thuyết rằng mã có giá trị cao sẽ có lợi nhuận tương lai cao hơn mã có giá trị thấp. Đánh giá yếu tố đúng cách là kỹ năng nền của mọi quant researcher. Chương này dùng kết quả nghiên cứu R1 của dự án làm ví dụ xuyên suốt.

## 5.1 Đổi câu hỏi: từ "có tăng không" sang "tốt hơn mã khác không"

Có hai cách đặt câu hỏi dự báo:

- **Chuỗi thời gian:** "FPT có tăng trong 10 phiên tới không?" Câu trả lời bị chi phối bởi **cả thị trường**: khi VN-Index giảm 5%, phần lớn mã đều giảm, bất kể đặc điểm riêng.
- **Mặt cắt ngang:** "Hôm nay, trong 360 mã đủ thanh khoản, mã nào sẽ tốt hơn mã nào?" Câu hỏi này **loại bỏ phần chung của thị trường**, chỉ giữ phần khác biệt giữa các mã.

Câu hỏi thứ hai dễ hơn nhiều, và đó là cách Qlib, Numerai, Alphalens làm. Ngay cả với danh mục chỉ mua, xếp hạng tốt vẫn có ích: bạn mua đầu bảng, còn rủi ro thị trường chung xử lý bằng một lớp riêng (lớp rủi ro, Chương 9).

:::bai-hoc
Hai thất bại đầu tiên của dự án (Giai đoạn 2.5 và 3) đều đặt câu hỏi kiểu chuỗi thời gian: "mã này có tăng hơn 2% không?". Mô hình chủ yếu học được **thị trường chung đang lên hay xuống** (hai đặc trưng thị trường chiếm 30–70% mức quan trọng), không học được mã nào tốt hơn. Đổi sang câu hỏi xếp hạng là bước ngoặt cho tín hiệu dương đầu tiên đứng vững ngoài mẫu.
:::

## 5.2 Các họ yếu tố kinh điển và 17 yếu tố của dự án

| Nhóm | Yếu tố | Định nghĩa | Chiều kỳ vọng | Nguồn gốc ý tưởng |
|---|---|---|---|---|
| Quán tính giá | `mom_12_1`, `mom_6_1` | Lợi nhuận 12 (6) tháng, bỏ tháng gần nhất | + | Jegadeesh và Titman (1993) |
| | `mom_3` | Lợi nhuận 3 tháng | + | |
| Đảo chiều ngắn hạn | `rev_1w`, `rev_1m` | Âm lợi nhuận 5 (20) phiên | + | Jegadeesh (1990); nghiên cứu HOSE |
| | `rsi_rev`, `gap_rev` | Âm RSI14; âm khoảng trống giá mở cửa | + | |
| Rủi ro | `low_vol` | Âm độ lệch chuẩn lợi nhuận ngày 60 phiên | + | Ang và cộng sự (2006) |
| | `max_rev` | Âm lợi nhuận ngày lớn nhất 20 phiên (tránh mã "xổ số") | + | Bali, Cakici và Whitelaw (2011) |
| Thanh khoản | `amihud` | \|lợi nhuận\| / tỷ đồng giao dịch, 20 phiên | + | Amihud (2002) |
| | `liquidity` | log giá trị giao dịch TB 20 phiên | − | |
| Giá | `low_price` | Âm log giá | − | Nghiên cứu HOSE: mã giá thấp kém hơn |
| Xu hướng | `high_52w` | Giá so với đỉnh 52 tuần | + | George và Hwang (2004) |
| | `trend_ma50`, `consistency` | Giá so với MA50; tỷ lệ phiên tăng trong 120 phiên | + | |
| Dòng tiền | `value_spike`, `vol_trend` | Giá trị GD hôm nay / TB 20 phiên trước; KL TB 5 / TB 60 phiên | ? | Giai đoạn 2.5 |

Hai chi tiết thiết kế quan trọng:

- **Bỏ tháng gần nhất** trong quán tính 12 tháng, vì lợi nhuận tháng gần nhất có xu hướng đảo chiều và làm nhiễu tín hiệu quán tính.
- **Chiều kỳ vọng được ghi trước khi chạy** (cột `sign` trong `FACTORS`). Nếu chọn chiều sau khi nhìn kết quả, mọi yếu tố đều "dương".

:::du-an
`src/research/factors.py`:
- `FACTORS` khai báo tên, nhóm, mô tả và chiều kỳ vọng;
- `symbol_factors` tính yếu tố cho một mã, sau khi đã làm sạch OHLC và điền phiên;
- `compute_factors` ghép mọi mã và thay giá trị vô cực bằng NaN.

Có `assert` chặn trùng tên giữa yếu tố và đặc trưng (`build_dataset` trong `src/research/run.py`), vì trùng tên đã từng gây rò rỉ dữ liệu (Chương 6).
:::

## 5.3 Đánh giá một yếu tố theo kiểu Alphalens

Với mỗi yếu tố và mỗi khoảng giữ h ∈ {5, 10, 20} phiên, dự án đo:

1. **RankIC theo ngày**: trung bình, tỷ lệ ngày dương, t-stat trên mẫu không chồng lấn, theo từng năm.
2. **Lợi nhuận vượt trội của 5 nhóm**: mỗi ngày chia mã thành 5 nhóm theo yếu tố; lợi nhuận vượt trội của nhóm = lợi nhuận TB của nhóm − lợi nhuận TB của cả tập mã. Đẹp nhất là 5 nhóm tăng đều (**đơn điệu**).
3. **Vòng quay của nhóm tốt nhất**: sau mỗi h phiên, bao nhiêu phần nhóm 5 bị thay mới.
4. **Lợi nhuận nhóm tốt nhất sau phí**, chỉ mua, không bán khống: phù hợp với nhà đầu tư cá nhân Việt Nam.

:::cong-thuc Lợi nhuận nhóm tốt nhất sau phí, quy về năm
<div class="f">(lợi nhuận vượt trội mỗi kỳ − vòng quay × chi phí một vòng) × (250 / h)</div>
:::

**Tiêu chí chọn yếu tố, xét trong mẫu (2018-03 → 2021-03):** t-stat của RankIC ≥ 2 theo đúng chiều kỳ vọng, **và** lợi nhuận nhóm tốt nhất sau phí > 0. Giai đoạn ngoài mẫu chỉ dùng để đánh giá cái đã chọn.

:::du-an
`src/research/analysis.py`:
- `daily_rank_ic`: RankIC theo ngày;
- `quantile_excess`: lợi nhuận vượt trội theo ngày × nhóm;
- `top_turnover`: vòng quay của nhóm cao nhất;
- `ic_summary`: trung bình và t-stat không chồng lấn;
- `analyze_factor`: gộp tất cả cho một yếu tố.

Chạy toàn bộ: `python -m src.research.run factors` → `reports/research/factors.json`.
:::

## 5.4 Kết quả R1: hầu hết yếu tố rất yếu trên HOSE

| Phát hiện | Chi tiết |
|---|---|
| Chỉ 2/17 yếu tố đạt tiêu chí trong mẫu | `consistency` (+, giữ 10 phiên) và `liquidity` (−, giữ 20 phiên) |
| Cả hai mất tác dụng ngoài mẫu | RankIC ngoài mẫu 0,011 (t 1,0) và 0,000 |
| Đảo chiều 1 tuần có thật nhưng phí ăn hết | `rev_1w` giữ 5 phiên: IC 0,018 (t 1,9) trong mẫu, 0,022 (t 2,4) ngoài mẫu. Nhóm tốt nhất thay 79% số mã mỗi kỳ → sau phí **−17% đến −23% mỗi năm** |
| Đột biến dòng tiền là tín hiệu **xấu** ổn định | `value_spike` giữ 5 phiên: t = −2,1 trong mẫu, −3,8 ngoài mẫu |
| Ba yếu tố tốt lên ngoài mẫu nhưng **không được chọn** | `low_vol` (IC 0,057, t 2,0), `max_rev` (0,041, t 2,1), `high_52w` (0,037), giữ 20 phiên |
| Tổ hợp theo chiều ghi sẵn | `composite_prior` (trung bình 17 yếu tố theo chiều kỳ vọng): IC giữ 20 phiên 0,041 trong mẫu, 0,028 ngoài mẫu; nhóm tốt nhất sau phí vẫn hơi âm |

Dòng thứ năm là bài học kỷ luật quan trọng nhất của R1. `low_vol` trông rất tốt ngoài mẫu. Nhưng nó **không đạt tiêu chí trong mẫu**, và nếu chọn nó sau khi đã thấy kết quả ngoài mẫu, giai đoạn ngoài mẫu trở thành giai đoạn **chọn**, không còn là giai đoạn **kiểm tra**. Muốn dùng `low_vol`, phải kiểm tra nó trên dữ liệu *mới* (tiền ảo, thị trường khác), không phải trên dữ liệu đã nhìn.

:::bai-hoc
**Chọn sau khi nhìn là tự lừa mình.** Mỗi lần bạn nhìn kết quả ngoài mẫu rồi sửa lựa chọn, giai đoạn ngoài mẫu mất đi một phần giá trị. Hãy viết tiêu chí chọn **trước**, chạy, rồi chấp nhận kết quả, kể cả khi nó gây thất vọng.
:::

## 5.5 IC dương chưa chắc kiếm được tiền

RankIC đo xếp hạng trên **toàn bộ** tập mã. Danh mục chỉ mua chỉ dùng **đầu bảng**. Hai thứ có thể không khớp. Ví dụ thật với `low_vol`, giữ 20 phiên, ngoài mẫu (Bài 5.2):

| Nhóm theo `low_vol` | 1 (biến động cao nhất) | 2 | 3 | 4 | 5 (biến động thấp nhất) |
|---|---|---|---|---|---|
| Lợi nhuận vượt trội TB mỗi kỳ | −0,32% | +0,03% | +0,11% | +0,19% | **−0,00%** |

IC dương (0,058) chủ yếu đến từ việc **nhóm 1 rất tệ**, không phải nhóm 5 rất tốt. Nhóm tốt nhất là nhóm 4. Một danh mục mua 20% mã có biến động thấp nhất sẽ gần như không thắng trung bình. Yếu tố này hữu ích để **tránh** mã biến động mạnh, hơn là để **chọn** mã.

:::phong-van
"IC của yếu tố là 0,05. Như vậy là tốt chưa?" Trả lời tốt: tuỳ. Cần biết thêm:
- t-stat trên mẫu không chồng lấn và độ ổn định theo năm;
- hình dạng 5 nhóm (đơn điệu hay không, lợi nhuận đến từ đầu hay cuối bảng);
- vòng quay và chi phí;
- tương quan với các yếu tố đã có (có thật sự mới không);
- chiến lược có bán khống được không.

IC 0,05 với vòng quay thấp và nhóm đầu tốt là rất tốt. IC 0,05 với vòng quay 80% mỗi tuần là vô dụng sau phí.
:::

## 5.6 Câu chuyện "đuổi theo đột biến"

Ý tưởng gốc của dự án: mã có **giá trị giao dịch đột biến kèm giá tăng mạnh** đang được dòng tiền lớn để ý, nên sẽ tăng tiếp. Giai đoạn 2.5 kiểm tra bằng bốn quy tắc đơn giản, chưa dùng mô hình. Một vị thế, vốn 2 triệu, lô chẵn, mua ở giá mở cửa t+1, giữ 5 phiên, có phí.

| Quy tắc (2018-03 → 2026-11) | Tổng | MaxDD | Số lệnh | Phí × 2 | Mua đuổi* |
|---|---|---|---|---|---|
| A: giá trị GD ≥ 3 lần TB20 và tăng ≥ 4% | −63,0% | 80,1% | 338 | −90,1% | 24% |
| B: như A, chỉ khi VN-Index trên MA50 | −76,9% | 85,1% | 224 | −85,2% | 20% |
| C: vượt đỉnh 20 phiên, bỏ mã vừa tăng trần | −85,9% | 87,5% | 206 | −86,6% | 1% |
| D: mọi ứng viên của bộ lọc | −86,2% | 91,7% | 377 | −91,2% | 19% |
| Ngẫu nhiên trong nhóm an toàn (trung vị) | −51,1% | 76,6% | 431 | | |
| VN-Index mua giữ | +47,6% | 45,3% | | | |

\* Tỷ lệ lệnh mà giá mở cửa phiên sau đã cao hơn giá đóng cửa ngày tín hiệu trên 3%.

Không quy tắc nào thắng VN-Index, cũng không thắng mốc ngẫu nhiên. Lưới 12 tổ hợp ngưỡng (giá trị GD gấp 2/3/5/8 lần, tăng 2/4/6%) đều cho lợi nhuận mỗi lệnh âm (từ −0,01% đến −0,70%), trong khi mốc ngẫu nhiên là +0,36%. Kết luận không phụ thuộc ngưỡng.

Phần thú vị nhất là **vì sao**. Đo lợi nhuận 5 phiên của mã xếp hạng 1 mỗi ngày, trước phí, theo hai cách mua:

{{fig:overnight|<b>Hình 5.1.</b> Nếu mua được ở giá đóng cửa ngày đột biến, quy tắc A lãi +0,92% mỗi lệnh. Mua ở giá mở cửa sáng hôm sau, mức giá mà nhà đầu tư thật sự mua được, thì lỗ −0,55%. Lợi thế nằm hết trong cú nhảy giá qua đêm.}}

Sáng hôm sau ngày đột biến, giá mở cửa đã cao hơn giá đóng cửa trung bình **1,1–2,6%**, rồi sau đó có xu hướng giảm lại. Đột biến càng mạnh, kết quả càng tệ. Nói cách khác: thị trường đã phản ánh thông tin trước khi bạn kịp mua, và người mua đuổi trả giá cao nhất.

:::bai-hoc
1. **Một quan sát đúng ("mã đột biến hay tăng tiếp") có thể không giao dịch được.** Luôn đo ở mức giá bạn thật sự khớp được.
2. **Mốc ngẫu nhiên tách được tác dụng của tín hiệu khỏi tác dụng của cách chọn tập mã.** Ở đây, chọn ngẫu nhiên một mã an toàn còn tốt hơn chọn theo đột biến.
3. Ý tưởng không mất hẳn: đột biến dòng tiền trở thành **đặc trưng** cho mô hình (`value_ratio20`) và **cảnh báo** cho mã đang giữ, không còn là quy tắc mua.
:::

## 5.7 Kết hợp nhiều yếu tố

Khi từng yếu tố đều yếu, kết hợp chúng là bước tự nhiên. Có hai cách:

- **Tổ hợp đơn giản:** trung bình thứ hạng phần trăm của các yếu tố đã nhân chiều. Không có tham số để khớp, nên rất khó overfit. Đây là mốc mà mọi mô hình phức tạp phải thắng.
- **Mô hình học máy:** để mô hình tự tìm trọng số và tương tác giữa các yếu tố (Chương 8). Mạnh hơn nhưng dễ tự lừa mình hơn.

Trong dự án, `composite_prior` (trung bình 17 yếu tố theo chiều ghi sẵn) có IC dương ở cả hai giai đoạn nhưng yếu. Mô hình xếp hạng `model_10` mạnh hơn rõ rệt (IC 0,044, t 3,5) và là tín hiệu duy nhất đi tiếp vào tiền ảo.

## 5.8 Bài tập chương 5

:::bai-tap
**Bài 5.1 [code].** Chạy `bt05_danh_gia_yeu_to.py low_vol 20`. So t ngây thơ với t không chồng lấn. Sau đó chạy với `rev_1w 5`, `value_spike 5`, `mom_12_1 20` và đối chiếu với bảng ở mục 5.4.

**Bài 5.2 [code].** Với `low_vol` và `max_rev`, giữ 20 phiên, nhóm nào có lợi nhuận vượt trội cao nhất ngoài mẫu? Điều đó nói gì về một danh mục chỉ mua 20% mã đầu bảng?

**Bài 5.3.** Nhóm tốt nhất của `rev_1w` thay 79% số mã mỗi 5 phiên, chi phí một vòng 0,4%. Ước lượng chi phí mỗi năm. Lợi nhuận vượt trội mỗi kỳ phải đạt bao nhiêu mới hoà vốn?

**Bài 5.4.** Thiết kế một yếu tố mới (ví dụ khoảng cách đến MA200, số phiên tăng trần trong 60 phiên, độ lệch của lợi nhuận ngày). **Viết tiêu chí chọn trước**, thêm yếu tố vào `symbol_factors` trên một nhánh riêng, chạy R1 chỉ trên giai đoạn trong mẫu, rồi mới nhìn ngoài mẫu.

**Bài 5.5.** `low_vol` không được chọn dù tốt ngoài mẫu. Đề xuất một cách **hợp lệ** để kiểm tra lại `low_vol` từ bây giờ.
:::
