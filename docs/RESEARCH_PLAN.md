# Kế hoạch nghiên cứu: thử từng hướng theo cách các dự án lớn làm

Tài liệu này tách riêng khỏi `PLAN.md`. `PLAN.md` mô tả hệ thống sẽ chạy hằng ngày; tài liệu này ghi lại các thí nghiệm để chọn ra **cái gì thực sự hiệu quả** trên HOSE trước khi đưa vào hệ thống.

Bối cảnh: ba hướng đã thử đều chưa thắng được việc mua giữ quỹ chỉ số:
- mua mã đột biến dòng tiền (Giai đoạn 2.5);
- dùng mô hình chọn 1 mã (Giai đoạn 3);
- chọn thời điểm vào/ra thị trường (hướng A).

Khi so với cách Qlib, Numerai, QuantConnect và Alphalens làm, có ba khác biệt lớn:
1. Họ dự đoán **thứ hạng tương đối** trong ngày, không dự đoán "tăng hay giảm".
2. Họ **đánh giá từng yếu tố riêng** trước khi xây mô hình.
3. Họ **giữ nhiều mã và đổi ít mỗi kỳ**.

## Nguyên tắc chung cho mọi thí nghiệm

- **Giao dịch như thật:** tín hiệu ngày t, khớp ở giá mở cửa t+1. Có phí mỗi chiều 0,15%, thuế bán 0,1%, T+2. Không mua được mã trần cả phiên, không bán được mã sàn cả phiên.
- **Tập mã nghiên cứu:** mã HOSE có giá trị giao dịch trung bình 20 phiên ≥ 1 tỷ và đã giao dịch ≥ 60 phiên. Điều kiện "giá vừa 2 triệu cho 100 cổ phiếu" được bỏ, vì danh mục nhiều mã sẽ mua **lô lẻ** (giả định có thêm trượt giá cho phần lô lẻ, xem R3).
- **Chia giai đoạn để tránh tự lừa mình:**
  - **Trong mẫu** 2018-03 → 2021-03: chỉ dùng để chọn yếu tố và tham số.
  - **Ngoài mẫu** 2021-03 → 2026-11: chỉ dùng để đánh giá. Mọi so sánh cuối cùng chỉ dựa vào giai đoạn này.
- **Đếm số lần thử.** Mỗi cấu hình chạy là một lần thử. Kết quả tốt nhất được điều chỉnh bằng **Deflated Sharpe Ratio** (Bailey và López de Prado) theo số lần thử.
- **Mô hình có yếu tố ngẫu nhiên** thì lấy trung bình nhiều seed, không báo kết quả của một seed.
- **Báo cáo mọi biến thể**, không chỉ cái đẹp nhất.
- **Mốc so sánh:**
  - VN30 mua giữ, ETF FUEKIV30 mua giữ;
  - danh mục **chọn ngẫu nhiên** có cùng số mã và cùng tần suất đổi (nhiều seed);
  - danh mục đều trọng số toàn bộ tập mã (chỉ để tham khảo, không thực hiện được với 2 triệu).

## Các hướng

### R1. Phân tích từng yếu tố (kiểu Alphalens)
Câu hỏi: trên HOSE, yếu tố nào thật sự phân biệt được mã tốt và mã xấu?

Các yếu tố đưa vào thử:

| Nhóm | Yếu tố | Kỳ vọng từ nghiên cứu |
|---|---|---|
| Quán tính giá | `mom_12_1` (12 tháng, bỏ tháng gần nhất), `mom_6_1`, `mom_3` | + |
| Đảo chiều ngắn hạn | `rev_1w`, `rev_1m`, `rsi_rev`, `gap_rev` | + (nghiên cứu HOSE: lợi nhuận 4 tuần đảo chiều ở tuần sau) |
| Rủi ro | `low_vol` (độ biến động 60 phiên thấp), `max_rev` (bỏ mã từng tăng sốc kiểu "xổ số") | + |
| Thanh khoản | `amihud` (kém thanh khoản), `liquidity` | + / ? |
| Giá | `low_price` | + (nghiên cứu HOSE: mã giá thấp kém hơn, nên kỳ vọng ngược lại) |
| Xu hướng | `high_52w` (gần đỉnh 52 tuần), `trend_ma50`, `consistency` (tỷ lệ phiên tăng trong 120 phiên) | + |
| Dòng tiền | `value_spike`, `vol_trend` | ? (Giai đoạn 2.5 cho thấy đột biến dòng tiền là tín hiệu xấu khi mua ở phiên sau) |

Cách đo, với mỗi yếu tố và mỗi khoảng giữ 5/10/20 phiên:
- **RankIC theo ngày**, tức tương quan thứ hạng giữa yếu tố và lợi nhuận mở cửa → mở cửa. Báo trung bình, tỷ lệ ngày dương, và t-stat tính trên các mẫu **không chồng lấn**.
- **Lợi nhuận vượt trội của 5 nhóm** chia theo yếu tố, so với trung bình tập mã, và độ chênh giữa nhóm 5 và nhóm 1.
- **Tần suất đổi mã của nhóm tốt nhất**, và lợi nhuận vượt trội của nhóm đó **sau phí** (chỉ mua, không bán khống).
- RankIC theo từng năm.

Tiêu chí chọn yếu tố, xét **trong mẫu**: t-stat của RankIC ≥ 2 theo đúng chiều, và lợi nhuận vượt trội của nhóm tốt nhất sau phí > 0.

### R2. Mô hình xếp hạng tương đối (kiểu Qlib/Numerai)
- **Nhãn:** thứ hạng phần trăm trong ngày của lợi nhuận mở cửa → mở cửa sau 10/20 phiên, giống CSRankNorm của Qlib.
- **Mô hình:** LightGBM hồi quy, đầu vào là 22 đặc trưng hiện có cộng các yếu tố R1. Walk-forward train 3 năm, test 6 tháng, khoảng đệm giữ+1 phiên. Lấy trung bình 3 seed.
- **Đo:** RankIC ngoài mẫu, lợi nhuận của 5 nhóm, rồi đưa vào danh mục R3.
- **So với yếu tố tổng hợp đơn giản:** trung bình thứ hạng của các yếu tố đạt tiêu chí R1, chọn trong mẫu. Đây là cách phổ biến và bền nhất.

### R3. Danh mục nhiều mã, đổi ít (kiểu TopkDropout)
- Giữ k mã có điểm cao nhất, chia đều vốn, mua lô lẻ được.
- Mỗi R phiên xét lại một lần. Mã đang giữ vẫn được giữ nếu còn nằm trong top k × hệ số đệm; chỉ bán mã rơi ra ngoài, rồi mua mã mới cho đủ k.
- Lưới thử: k ∈ {1, 5, 10}, R ∈ {5, 10, 20}, hệ số đệm ∈ {1, 2}.
- Trượt giá phần lô lẻ: 0,2% mỗi chiều. Kiểm tra lại với 0% và 0,5%.

### R4. Lớp quản lý rủi ro (từ hướng A)
Áp lên danh mục R3: khi tín hiệu thị trường xấu thì bán hết, giữ tiền. Thử ba lựa chọn: không dùng lớp rủi ro; VN30 > MA200; độ rộng thị trường > 50%.

### Tổ hợp
Mỗi tín hiệu được chạy qua lưới R3 × R4. Các tín hiệu gồm:
- từng yếu tố đạt tiêu chí;
- yếu tố tổng hợp;
- mô hình R2;
- ngẫu nhiên (mốc).

So sánh trên giai đoạn ngoài mẫu.

## Tiêu chí "hiệu quả"
Một tổ hợp được coi là hiệu quả khi **ngoài mẫu**:
1. thắng VN30 và ETF mua giữ sau phí;
2. thắng ít nhất 80% danh mục ngẫu nhiên cùng cấu hình;
3. Deflated Sharpe ≥ 0,95 sau khi tính đủ số lần thử;
4. kết quả vẫn dương khi trượt giá lô lẻ là 0,5%;
5. không phụ thuộc vào 1–2 năm đặc biệt.

Tiêu chí MaxDD < 15% ở mục 7 của `PLAN.md` vẫn được báo cáo. Với danh mục cổ phiếu không có lớp rủi ro, gần như không thể đạt tiêu chí này.

## Chưa làm (thiếu dữ liệu)
- Yếu tố cơ bản như P/E, P/B, ROE, quy mô theo vốn hóa lịch sử: cần dữ liệu báo cáo tài chính và số cổ phiếu theo thời gian.
- Dữ liệu trong phiên (để mua ở phiên ATC).
- Dữ liệu mã đã huỷ niêm yết (sai lệch sống sót).

## Kết quả

Chạy lại toàn bộ: `python -m src.research.run all` (các bước lẻ: `data`, `factors`, `model`, `combos`, `robust`). Kết quả chi tiết nằm trong `reports/research/`. Dữ liệu nghiên cứu gồm 426.609 dòng của 367 mã đủ thanh khoản, giai đoạn 2018-03 → 2026-11.

### R1 – từng yếu tố (2026-11-03)
- **Hầu hết yếu tố rất yếu trên HOSE.**
  - Trong mẫu, chỉ 2/17 yếu tố đạt tiêu chí: `consistency` (+, giữ 10 phiên) và `liquidity` (−, thanh khoản thấp hơn thì tốt hơn, giữ 20 phiên).
  - Ngoài mẫu, cả hai mất tác dụng: RankIC 0,011 (t 1,0) và 0,000.
- **Đảo chiều 1 tuần (`rev_1w`) có thật nhưng phí ăn hết.**
  - Khi giữ 5 phiên, RankIC 0,018 (t 1,9) trong mẫu và 0,022 (t 2,4) ngoài mẫu.
  - Nhưng nhóm tốt nhất phải thay 79% số mã mỗi kỳ, nên sau phí lỗ −17% đến −23%/năm.
  - Kết quả này khớp với nghiên cứu về HOSE: lãi từ chiến lược đi ngược đám đông gần như hết sau phí.
- **Đột biến dòng tiền (`value_spike`) là tín hiệu xấu ổn định:** khi giữ 5 phiên, t = −2,1 trong mẫu và −3,8 ngoài mẫu. Khẳng định lại kết luận Giai đoạn 2.5.
- **Ba yếu tố tốt lên ở giai đoạn ngoài mẫu** khi giữ 20 phiên: `low_vol` (IC 0,057, t 2,0), `max_rev` (0,041, t 2,1), `high_52w` (0,037). Vì chúng không đạt tiêu chí trong mẫu, **không được chọn**: chọn sau khi đã thấy kết quả ngoài mẫu là tự lừa mình.
- **`composite_prior`** là trung bình 17 yếu tố theo chiều ghi sẵn trước khi chạy, không chọn bằng dữ liệu. RankIC khi giữ 20 phiên là 0,041 trong mẫu và 0,028 ngoài mẫu: dương ở cả hai giai đoạn nhưng yếu. Nhóm tốt nhất sau phí vẫn hơi âm (−1,5% / −2,3% mỗi năm).

### R2 – mô hình xếp hạng (2026-11-03)
LightGBM hồi quy trên nhãn là thứ hạng lợi nhuận trong ngày; 39 đầu vào (22 đặc trưng và 17 yếu tố); trung bình 3 seed.

| Mô hình | Giữ | RankIC ngoài mẫu | t | IC > 0 | Nhóm tốt nhất sau phí, mỗi năm |
|---|---|---|---|---|---|
| model_10 | 5 / 10 / 20 | 0,040 / 0,044 / 0,044 | 4,3 / 3,6 / 2,7 | 61–62% | +3,3% / +5,3% / +3,4% |
| model_20 | 5 / 10 / 20 | 0,025 / 0,033 / 0,039 | 3,2 / 3,0 / 2,3 | 59–63% | +2,7% / +4,8% / +2,8% |

- **Đây là tín hiệu dương đầu tiên đứng vững ngoài mẫu**, với mức IC ngang mô hình chuẩn của Qlib (0,04–0,05).
- Đặc trưng quan trọng nhất là `low_price`, `low_vol`, `mom_12_1`, `mom_3`, cùng hai đặc trưng thị trường. Khớp với Gu–Kelly–Xiu (quán tính giá, độ biến động) và nghiên cứu HOSE về giá thấp.
- Dừng sớm sau rất ít cây (1–46): tín hiệu yếu, mô hình phải đơn giản.

### R3 + R4 – tổ hợp (2026-11-03)
Ngoài mẫu 2021-03-22 → 2026-11-02, vốn 2 triệu, trượt giá lô lẻ 0,2%. Thử 270 cấu hình: 5 tín hiệu × k {1, 5, 10} × R {5, 10, 20} × đệm {1, 2} × 3 lớp rủi ro. Mỗi cấu hình so với 5 danh mục ngẫu nhiên.

Mốc so sánh: VN30 mua giữ +51,3% (MaxDD 42,5%); ETF FUEKIV30 +26,9% (từ 2022-01, MaxDD 41,3%); đều trọng số tập mã +24,5% (không phí, MaxDD 58,8%).

- **Không cấu hình nào đạt đủ 4 tiêu chí cốt lõi.** Rào cản chính là Deflated Sharpe sau 270 lần thử: cao nhất chỉ 0,46.
- **Các con số lớn nhất (+290% đến +414%) đều đến từ k = 1** (một mã), sụt giảm 21–55% và DSR 0,22–0,46. Đây là may rủi của danh mục một mã, không dùng được.
- **Ảnh hưởng của từng tham số** (trung vị tổng lợi nhuận trên mọi tín hiệu):
  - k: 1 → 12,1%; 5 → 26,0%; 10 → 15,1%.
  - R: 5 phiên → −8,5% (phí 14,8%/năm); 10 → 40,8%; 20 → 30,2%.
  - Đệm: 1 → 11,7%; 2 → 29,5%.
  - Lớp rủi ro: không có → 5,0% (MaxDD 61%); VN30 > MA200 → 22,7% (MaxDD 38%); độ rộng > 50% → 26,3% (MaxDD 36%).
- **Họ cấu hình `model_10`, k {5, 10}, R {10, 20}, đệm 2 thắng VN30 ở 11/12 cấu hình** và thắng cả 5 danh mục ngẫu nhiên ở mọi cấu hình. Với lớp rủi ro VN30 > MA200: tổng +64% đến +122%, MaxDD 29–33%.
- `model_20` thắng VN30 ở 6/12 cấu hình; `composite_prior` 1/12; `liquidity(−)` 5/12; `consistency(+)` 0/12.
- **Danh mục ngẫu nhiên trong cùng tập mã thua rất nặng** (trung vị −66% đến +7%) vì phí 6–11%/năm. Thắng ngẫu nhiên là điều kiện cần, chưa phải điều kiện đủ.
- Mọi cấu hình đều có MaxDD > 15%.

### Kiểm tra độ bền họ `model_10` (2026-11-03)
Họ cấu hình được khai báo trước khi kiểm tra: k {5, 10}, R {10, 20}, đệm 2, 3 lớp rủi ro, tức 12 cấu hình. Kết quả ở `reports/research/robustness.json`.

| Kiểm tra | Kết quả |
|---|---|
| Thắng VN30 (+51,3%) | 11/12 cấu hình với seed 1–3; **8/12 với seed 4–6** |
| Thắng 30 danh mục ngẫu nhiên | 80–100% ở mọi cấu hình |
| Trượt giá lô lẻ 0% | +40% đến +181% |
| **Trượt giá lô lẻ 0,5%** | **chỉ 1–2/12 cấu hình còn thắng VN30**; có cấu hình lỗ |
| Chỉ dùng lô chẵn | k = 10 ≈ 0% (gần như không mua được); k = 5 từ +7% đến +170%, dao động mạnh |
| Từng năm so với VN30 | Chỉ thắng 2–3/6 năm. Trung vị của họ / VN30: 2021 **+98% / +28%**, 2022 **−8% / −35%**, 2023 +12% / +13%, 2024 0% / +19%, 2025 +5% / +51%, 2026 −16% / −11% |
| MaxDD | 21–33% khi có lớp rủi ro; 52–62% khi không |

RankIC của mô hình **dương ở tất cả các năm**: 2021 0,024; 2022 0,056; 2023 0,018; 2024 0,005; 2025 0,065; 2026 0,108. Năm nhóm lợi nhuận tăng đều (giữ 10 phiên): −0,38%, −0,20%, −0,04%, +0,17%, +0,44%. **Khả năng chọn mã là có thật**, nhưng lợi thế so với VN30 đến chủ yếu từ năm 2021–2022.

### Phát sinh: chỉ chọn trong 50 mã thanh khoản cao nhất (2026-11-03)
Mục đích: kiểm tra xem tập mã chủ yếu là mã vừa và nhỏ có phải nguyên nhân thua VN30 trong 2023–2025 không. Kết quả ở `reports/research/largecap.json`.
- Chia đều vốn vào 50 mã này, chưa tính phí, chỉ được **+3,4%**, so với VN30 +51,3%. VN30 tính theo vốn hóa nên tăng nhờ vài mã rất lớn; nhóm giao dịch sôi động nhất thì gần như đi ngang.
- Danh mục `model_10` chọn trong 50 mã này: từ −30% đến +25%, thua VN30 ở 5–6/6 năm.
- **Giới hạn vào nhóm mã lớn không giải quyết được vấn đề.** Muốn bám VN30 cần dữ liệu vốn hóa theo thời gian, mà hiện chưa có.

### Phát sinh: tăng vốn (2026-11-03)
Chạy họ `model_10` (k {5, 10}, R {10, 20}, đệm 2, 3 lớp rủi ro) với vốn 2/10/30/100 triệu, **chỉ mua lô chẵn, không có trượt giá lô lẻ**. Mỗi cấu hình so với 10 danh mục ngẫu nhiên. Lệnh chạy: `python -m src.research.run capital`. Kết quả ở `reports/research/capital.json`.

| Vốn | Tổng (trung vị) | Thắng VN30 (+51,3%) | MaxDD trung vị | Số mã giữ TB | Thắng ngẫu nhiên |
|---|---|---|---|---|---|
| 2 triệu | +4,8% | 1/12 | 6% (gần như không mua được gì) | 0,4 | 75% |
| 10 triệu | +147% | 12/12 | 21% | 5,3 | 100% |
| 30 triệu | +114% | 12/12 | 22% | 5,4 | 100% |
| 100 triệu | +119% | 12/12 | 27% | 5,4 | 100% |

- Từ 10 triệu trở lên, phí còn 3–6% mỗi năm, so với 6–11% khi phải mua lô lẻ. Khi có lớp rủi ro, MaxDD còn 17–31%.
- **Thắng VN30 vẫn chủ yếu nhờ năm 2021–2022.** Trung vị của họ / VN30, với 10 triệu: 2021 +97% / +28%; 2022 −4% / −35%; 2023 +14% / +13%; 2024 +6% / +19%; 2025 +19% / +51%; 2026 −12% / −11%. Chỉ thắng 3/6 năm.
- Lần chạy này cộng thêm 48 lần thử, nên tổng số lần thử lên khoảng 354. Kết quả vẫn là của một mô hình trên một giai đoạn ngoài mẫu.

## Kết luận nghiên cứu (2026-11-03)

Tổng số lần thử giao dịch: 270 (lưới tổ hợp) + 24 (độ bền) + 12 (nhóm mã lớn) = 306. Chưa tính 17 yếu tố × 3 khoảng giữ ở R1 và 2 mô hình ở R2.

1. **Có tìm thấy khả năng chọn mã thật, nhưng nhỏ:** mô hình xếp hạng R2 (`model_10`) có RankIC ngoài mẫu khoảng 0,04, dương ở mọi năm. Đây là phát hiện tích cực duy nhất đứng vững ngoài mẫu trong toàn bộ dự án.
2. **Với 2 triệu, chưa biến được lợi thế đó thành lợi nhuận đáng tin hơn mua giữ VN30/ETF:**
   - Phí giao dịch cộng trượt giá lô lẻ chiếm 6–11% mỗi năm. Chỉ cần trượt giá 0,5% thay vì 0,2% là gần như mất hết phần thắng.
   - Phần thắng VN30 tập trung vào năm 2021–2022. Từ 2023 danh mục thua VN30, vì VN30 tăng nhờ vài mã vốn hóa rất lớn.
   - Deflated Sharpe sau khoảng 300 lần thử cao nhất 0,46, dưới ngưỡng 0,95.
   - Không cấu hình nào đạt đủ tiêu chí ở mục "Tiêu chí hiệu quả".
3. **Những điều chắc chắn rút ra:**
   - Không giữ 1 mã.
   - Không đổi mã mỗi tuần (R = 5 phiên → trung vị −8,5%).
   - Dùng vùng đệm để đổi ít.
   - Lớp rủi ro gần như luôn giảm MaxDD (61% → 36–38%) và tăng lợi nhuận trung vị.
   - Mua đuổi mã đột biến dòng tiền thì lỗ.
   - Đảo chiều ngắn hạn có thật nhưng phí ăn hết.
4. **Khuyến nghị cho vốn 2 triệu:**
   - **Cốt lõi:** mua và giữ ETF VN30 (FUEKIV30), dùng lô lẻ để đầu tư hết vốn. Có thể thêm lớp rủi ro (VN30 > MA200 hoặc độ rộng > 50%) để giảm sụt giảm, chấp nhận lãi có thể thấp hơn.
   - **Nếu muốn tiếp tục chọn mã:** chạy thử `model_10` (k = 5, R = 10–20, đệm 2, có lớp rủi ro) bằng **tiền ảo**, mục đích chính là **đo trượt giá lô lẻ thật**. Đó là yếu tố quyết định kết quả. Chỉ dùng tiền thật khi trượt giá thực tế ≤ 0,2% và kết quả tiền ảo theo kịp mô phỏng.
5. **Hướng có thể mở rộng sau:**
   - dữ liệu vốn hóa và báo cáo tài chính theo thời gian, để có yếu tố cơ bản (giá trị, chất lượng) và bám VN30 đúng cách;
   - dữ liệu mã đã huỷ niêm yết;
   - đo chi phí lô lẻ thực tế.
