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

## Giai đoạn 2.0

Quy tắc chung cho mọi nghiên cứu từ 11/2026: chỉ dùng dữ liệu đến 30/10/2026; giai đoạn tiền ảo (từ 02/11/2026) để dành làm kiểm chứng ngoài mẫu sạch. Ghi giả thuyết và tiêu chí đạt trước khi chạy. Tiền ảo `model_10` không đổi đến hết 3 tháng.

### P3 – sai lệch sống sót (2026-11-11)

**Giả thuyết:** nghiên cứu chỉ gồm mã đang ở HOSE, nên bỏ sót các mã bị huỷ niêm yết hoặc bị chuyển sang UPCoM (thường là mã tệ nhất). Kết quả backtest vì vậy quá lạc quan. Đồng thời, việc tính cả giai đoạn trước khi mã chuyển lên HOSE là "biết trước" mã nào sẽ lớn mạnh.

**Dữ liệu** (`python -m src.data.former fetch|classify|validate`):
- Tải lịch sử 1.050 mã đã huỷ niêm yết hoặc đang ở UPCoM từ VCI, có 980 mã có dữ liệu. VCI giữ lịch sử mã đã huỷ niêm yết đầy đủ hơn KBS (ROS: VCI 1.148 phiên, KBS 34 phiên).
- Không nguồn nào cho biết lịch sử sàn của từng mã. VCI chỉ cho sàn cuối cùng: FLC, HAI, TGG từng ở HOSE nhưng nay được ghi là UPCoM. Vì vậy phải suy ra sàn của từng quý từ hai dấu hiệu:
  - biên độ giá: HOSE ±7%, HNX ±10%, UPCoM ±15%;
  - bước giá: HOSE dùng 10đ/50đ, HNX và UPCoM luôn dùng 100đ.
- Sai số, đo trên 4 quý gần nhất của các mã đã biết sàn:
  - 2,4% số quý của mã UPCoM bị nhận nhầm là HOSE (ví dụ QTP, VGI);
  - 3,3% số quý của mã HOSE bị coi là không phải HOSE, phần lớn là mã mới chuyển từ UPCoM lên (KLB, MCH, VBB...).
- Kết quả: 219 mã từng ở HOSE với 295 khoảng thời gian. Mã có số liệu khớp với thực tế: FLC, HAI, ROS, TGG, HVG, ITA, AMD, TCD...

**Thí nghiệm** (`python -m src.research.survivorship`): dùng cùng quy trình, train lại walk-forward `model_10` với seed 1–3, trên ba biến thể:
- base: như hiện tại;
- former: thêm mã đã rời HOSE, chỉ trong thời gian còn ở HOSE;
- full: như former, và mã hiện tại cũng chỉ được chọn khi đã ở HOSE.

| | base | former | full |
|---|---|---|---|
| Số mã / dòng | 366 / 426 nghìn | 460 / 462 nghìn | 455 / 441 nghìn |
| Lợi nhuận 10 phiên TB của dòng được thêm | – | −0,29% (cả tập +0,43%) | −0,29% |
| RankIC ngoài mẫu (t) | 0,045 (3,7) | 0,052 (4,3) | 0,049 (3,8) |
| Nhóm 5 − nhóm 1 mỗi 10 phiên | 0,83% | 0,89% | 0,82% |
| Tiền ảo: 10 triệu, k5 R10, VN30>MA200, lô chẵn | +189% | +202% | +142% |
| Không lớp rủi ro | +153% | +153% | +56% |
| 2 triệu, lô lẻ, trượt giá 0,2% | +136% | +152% | +93% |

Kịch bản xấu nhất "mã ngừng giao dịch hẳn thì mất trắng" cho kết quả giống hệt, vì mô hình chưa từng giữ mã nào bị kẹt.

**Kết luận:**
1. **Sai lệch sống sót có thật ở cấp tập mã:** các mã bị bỏ sót có lợi nhuận kém hơn trung bình khoảng 0,8 điểm phần trăm mỗi 10 phiên. Mọi chỉ số "đều trọng số tập mã" trước đây đều bị thổi phồng.
2. **`model_10` không bị ảnh hưởng:**
   - IC và chênh lệch giữa các nhóm không giảm, thậm chí tăng nhẹ: mô hình tự tránh các mã yếu.
   - Trong backtest base, chỉ có 12/344 lệnh mua mã khi mã chưa lên HOSE. Cấm các lệnh này thì lợi nhuận đổi từ +188,9% thành +188,0%.
3. **Phát hiện quan trọng hơn: tổng lợi nhuận của danh mục 5 mã rất nhạy với việc train lại.**
   - Ba biến thể có IC gần như nhau mà lợi nhuận dao động từ +142% đến +202%.
   - Nhưng riêng thay đổi tập mã chỉ làm lợi nhuận đổi khoảng 1%. Như vậy phần chênh còn lại đến từ mô hình được train lại trên dữ liệu hơi khác.
   - Các con số kiểu "+155%" hay "R = 5 cho +243%" vì vậy có sai số hàng chục điểm phần trăm. Muốn so sánh hai cấu hình thì phải so phân phối kết quả qua nhiều lần train và nhiều seed, không so một con số.
4. **Từ giờ, nghiên cứu cho bản 2.0 (P1, P2, P7) dùng tập "full"**, vì đây là tập trung thực hơn. Tiền ảo `model_10` giữ nguyên.

### Công cụ: phân phối kết quả qua nhiều nhóm seed (2026-11-12)

`python -m src.research.distribution --variant full --groups 10`: train walk-forward `model_10` 10 lần, mỗi lần một nhóm 3 seed mới (1000–1029, không trùng seed 1–6 đã dùng để chọn cấu hình). Mọi cấu hình danh mục được chạy trên cùng 10 mô hình đó. Công cụ báo:
- phân phối kết quả: trung vị, p10, p90;
- so sánh theo cặp với cấu hình đang chạy: trên cùng một mô hình, cấu hình nào hơn bao nhiêu lần trong 10, kèm kiểm định dấu.

Từ nay mọi so sánh dùng công cụ này, không dùng một con số đơn lẻ.

**Kết quả đầu tiên** (tập full, vốn 10 triệu, lô chẵn, ngoài mẫu từ 22/03/2021). RankIC dao động 0,048–0,060, trung vị 0,052.

| Cấu hình | Trung vị | p10 – p90 | Thấp nhất – cao nhất | MaxDD (trung vị) | So theo cặp với k5 R10 VN30 |
|---|---|---|---|---|---|
| k5 R10 VN30 (tiền ảo) | +110% | +60% … +168% | +59% … +187% | 24% | – |
| k5 R5 VN30 (danh mục bóng) | +154% | +121% … +217% | +108% … +309% | 22% | thắng 9/10, p = 0,02 |
| k5 R20 VN30 | +54% | +35% … +92% | +29% … +128% | 36% | thua 10/10 |
| k10 R10 VN30 | +110% | +82% … +125% | +77% … +126% | 18% | 4/10, p = 0,75 |
| k5 R10 không lớp rủi ro | +138% | +85% … +200% | +65% … +201% | 49% | 8/10, p = 0,11 |

Danh mục điểm ngẫu nhiên có cùng cấu hình (lấy trung vị) đạt từ −32% (R5) đến +20% (R20); chênh lệch này chủ yếu do phí giao dịch.

**Nhận xét:**
- Chỉ riêng việc train lại đã làm lợi nhuận của cấu hình tiền ảo dao động từ +59% đến +187%.
- R5 hơn R10 trên cùng mô hình ở 9/10 nhóm, nên ưu thế này không phải nhờ may mắn với seed. Nhưng R5 được chọn sau khi nhìn chính giai đoạn dữ liệu này: kiểm định theo cặp chỉ loại được nhiễu do mô hình, không loại được thiên lệch do chọn cấu hình. Danh mục bóng `model_10_r5` sẽ phân xử bằng dữ liệu mới.
- k10 có cùng trung vị với k5 nhưng phân phối hẹp hơn và MaxDD thấp hơn.

### P1 – dòng tiền khối ngoại (ghi trước khi chạy, 2026-11-12)

**Dữ liệu:** VCI IQ (`python -m src.data.flows fetch`), lịch sử từ trước 2018 cho cả mã đã rời HOSE. Nguồn có giá trị mua/bán của khối ngoại (khớp lệnh và thỏa thuận), room, tỉ lệ sở hữu, số cổ phiếu, vốn hóa, giá trị thỏa thuận, tổng khối lượng đặt mua/bán, dư mua/dư bán cuối phiên. Số liệu khớp CafeF. **Tự doanh bị bỏ:** nguồn công khai chỉ có khoảng 1 năm lịch sử.

**Giả thuyết:** dòng tiền tổ chức (khối ngoại) mang thông tin mà giá và khối lượng chưa phản ánh hết. Mỗi yếu tố có chiều kỳ vọng ghi trước như sau:

| Yếu tố | Định nghĩa (đến hết ngày t) | Chiều kỳ vọng |
|---|---|---|
| `fnet_5`, `fnet_20` | Khối ngoại mua ròng 5 / 20 phiên ÷ giá trị giao dịch cùng kỳ | + |
| `fnet_mcap_20` | Khối ngoại mua ròng 20 phiên ÷ vốn hóa | + |
| `fown_chg_20` | Thay đổi tỉ lệ sở hữu của khối ngoại trong 20 phiên | + |
| `froom_used` | Tỉ lệ room đã dùng (gần hết room thì khối ngoại không mua thêm được) | − |
| `fpart_20` | (Ngoại mua + ngoại bán) ÷ (2 × giá trị giao dịch), 20 phiên | + |
| `deal_share_20` | Giá trị thỏa thuận ÷ giá trị giao dịch, 20 phiên | − |
| `order_imb_5` | (Đặt mua − đặt bán) ÷ (đặt mua + đặt bán), trung bình 5 phiên (đám đông) | − |
| `unmatched_imb` | (Dư mua − dư bán) ÷ (dư mua + dư bán) cuối phiên t | + |
| `size` | Âm log vốn hóa | + |
| `turnover_20` | Giá trị giao dịch 20 phiên ÷ vốn hóa | − |

**Quy trình:** tập "full" (P3), dữ liệu đến 30/10/2026, khoảng giữ 10 phiên.
1. **Bước A:** phân tích từng yếu tố theo kiểu R1. Chọn yếu tố có |t| ≥ 2 trong mẫu (2018 – 03/2021) và còn lời sau phí.
2. **Bước B:** so `model_10` với 39 đầu vào cũ và `model_10` thêm 11 yếu tố dòng tiền. Cả hai dùng cùng 10 nhóm seed, so theo cặp.

**Tiêu chí đạt, đặt trước khi chạy.** Đạt cả ba thì đưa vào tiền ảo song song dưới dạng ứng viên bản 2.0:
1. RankIC ngoài mẫu tăng ở ít nhất 8/10 nhóm seed, và trung vị phần tăng > 0;
2. lợi nhuận của cấu hình tiền ảo (k5 R10 VN30>MA200, 10 triệu, lô chẵn) cao hơn ở ít nhất 7/10 nhóm, và trung vị chênh lệch > 0;
3. RankIC tăng ở ít nhất 4/6 năm ngoài mẫu: phần cải thiện không đến từ một năm duy nhất.

Số lần thử của P1 là 11 yếu tố ở bước A và 1 phép so sánh mô hình ở bước B. Nếu phải thử thêm biến thể nào, sẽ ghi lại tại đây.

**Kết quả P1** (`python -m src.research.flow_factors`, 2026-11-12). Dữ liệu dòng tiền có cho 624/626 mã; riêng VLB và BHA bị loại vì khoảng 4% số phiên có số liệu room vô lý.

Bước A, khoảng giữ 10 phiên:

| Yếu tố | Kỳ vọng | IC trong mẫu (t) | IC ngoài mẫu (t) | Ròng/năm ngoài mẫu |
|---|---|---|---|---|
| `fnet_5` | + | −0,023 (−2,0) | −0,003 (0,2) | −4,2% |
| `fnet_20` | + | −0,029 (−3,3) | −0,003 (−0,7) | −1,4% |
| `fnet_mcap_20` | + | −0,034 (−3,5) | 0,003 (0,0) | 0,2% |
| `fown_chg_20` | + | −0,032 (−3,5) | 0,005 (0,2) | 0,2% |
| `froom_used` | − | 0,030 (1,3) | 0,035 (2,3) | 2,2% |
| `fpart_20` | + | 0,028 (1,4) | 0,043 (3,4) | 2,1% |
| `deal_share_20` | − | 0,015 (0,5) | 0,020 (1,8) | −0,6% |
| `order_imb_5` | − | 0,041 (4,3) | 0,027 (4,0) | −1,0% |
| `unmatched_imb` | + | 0,038 (4,5) | 0,030 (3,4) | −2,4% |
| `size` | + | −0,024 (−0,9) | −0,040 (−2,6) | 3,8% |
| `turnover_20` | − | −0,033 (−1,5) | −0,030 (−1,8) | −0,6% |

- **Khối ngoại mua ròng:** trong mẫu là tín hiệu ngược (khối ngoại mua ròng thì 10 phiên sau mã kém hơn, t từ −2 đến −3,5), nhưng **ngoài mẫu biến mất hoàn toàn** (IC ≈ 0). Theo quy tắc chọn của R1, cả 4 yếu tố này đều đã được chọn, rồi thất bại ngoài mẫu. Đây đúng là cái bẫy "chọn trong mẫu".
- **Áp lực lệnh đặt** (`order_imb_5`, `unmatched_imb`) **ổn định ở cả hai giai đoạn** (t từ 3,4 đến 4,5). Riêng `order_imb_5` có chiều ngược kỳ vọng: đặt mua nhiều thì 10 phiên sau mã tốt hơn. Nhưng hai yếu tố này đổi nhanh, nên nếu dùng riêng thì phí ăn hết lợi nhuận.
- `size` ngoài mẫu âm: mã vốn hóa lớn thắng, khớp với đợt tăng của VN30 từ 2023.

Bước B, `model_10` thêm 11 yếu tố, 10 nhóm seed, so theo cặp:
- RankIC tăng ở 9/10 nhóm (trung vị +0,0076, khoảng +15%) và tăng ở 5/6 năm.
- Lợi nhuận của cấu hình tiền ảo **thấp hơn** ở 7/10 nhóm (trung vị −49%, p = 0,34). k10 R10 thua 9/10 (p = 0,02).
- **Phần RankIC tăng thêm nằm ở nhóm đáy:**
  - 20% mã điểm thấp nhất có lợi nhuận vượt trội −0,58% mỗi 10 phiên (mô hình cũ −0,40%), tệ hơn ở 10/10 nhóm, tức là mô hình nhận ra mã xấu tốt hơn;
  - 20% mã điểm cao nhất không khá hơn (0,50% so với 0,53%);
  - top 5 chỉ nhỉnh hơn một chút (0,80% so với 0,77%, ở 7/10 nhóm).

  Danh mục chỉ mua (Việt Nam không cho bán khống) không kiếm được tiền từ việc nhận ra mã xấu hơn.

**Kết luận P1: KHÔNG ĐẠT** (đạt 2/3 tiêu chí, trượt tiêu chí lợi nhuận). Không đưa vào tiền ảo.

**Bài học:** RankIC đo cả tập mã. Với chiến lược chỉ mua top k, chỉ số cần theo dõi là **chất lượng ở đuôi trên**: lợi nhuận vượt trội của top k và top 20%. Từ nay, báo cáo nghiên cứu ghi cả hai.

**Hướng tiếp theo** (mỗi hướng là lần thử mới, phải ghi trước):
- dùng áp lực lệnh đặt làm **bộ lọc bán** cho mã đang giữ khi mã rơi xuống nhóm đáy, thay vì làm đầu vào chọn mua;
- train mô hình với mục tiêu chú trọng đuôi trên (ví dụ nhãn chỉ phân biệt top 20%, hoặc hàm mất mát xếp hạng kiểu LambdaRank).

### P7 – ràng buộc ngành (ghi trước khi chạy, 2026-11-12)

**Dữ liệu:** phân ngành ICB cấp 2 (19 nhóm, ví dụ 8300 ngân hàng, 8600 bất động sản, 8700 dịch vụ tài chính) từ danh sách mã của VCI, có cho 454/455 mã của tập full. Đây là phân ngành hiện tại, không có lịch sử, nhưng một doanh nghiệp hiếm khi đổi ngành.

**Giả thuyết:** chọn top 5 theo điểm mô hình dễ dồn vào một ngành đang có sóng (ví dụ chứng khoán năm 2021). Giới hạn số mã mỗi ngành sẽ giảm rủi ro tập trung, nên MaxDD thấp hơn và lợi nhuận đã điều chỉnh rủi ro tốt hơn, trong khi tổng lợi nhuận không giảm nhiều.

**Cách làm:** dùng cấu hình tiền ảo (k5 R10 đệm 2, VN30>MA200, 10 triệu, lô chẵn) và 10 mô hình của công cụ phân phối (tập full, seed 1000–1029, không train lại). Bộ mô phỏng bỏ qua mã mới nếu ngành của nó đã đủ số mã đang giữ. Vùng đệm (tập mã được giữ) cũng tính theo bảng xếp hạng đã áp ràng buộc: mỗi ngành góp tối đa giới hạn × đệm mã. Nếu không làm vậy, mã được mua nhờ ràng buộc sẽ bị bán ngay ở lần xét lại sau, vì nằm ngoài top của bảng xếp hạng gốc. Test đã phát hiện lỗi này trước khi chạy. Hai lần thử:
- tối đa 2 mã mỗi ngành (biến thể chính);
- tối đa 1 mã mỗi ngành.

**Tiêu chí đạt**, so theo cặp với cấu hình không ràng buộc:
1. MaxDD thấp hơn ở ít nhất 7/10 nhóm seed;
2. Sharpe cao hơn ở ít nhất 7/10 nhóm;
3. tổng lợi nhuận không giảm quá 10 điểm phần trăm (theo trung vị chênh lệch).

Báo kèm chất lượng ở đuôi trên (lợi nhuận vượt trội của các mã thực sự được mua), theo bài học của P1.

**Kết quả P7** (`python -m src.research.sectors`, 2026-11-12). Có ngành cho 100% số mã.

Khi không ràng buộc, top 5 theo điểm **chỉ có 15% số ngày có từ 3 mã cùng ngành trở lên**. Tỉ trọng ngành của top 5: xây dựng & vật liệu 17%, bất động sản 15%, ngân hàng 10%, hàng & dịch vụ công nghiệp 10%. Nói cách khác, mô hình vốn đã chọn khá phân tán.

| Cấu hình (trung vị 10 nhóm seed) | Lợi nhuận | MaxDD | Sharpe | Lãi TB mỗi lệnh | Tỉ lệ lệnh có lãi |
|---|---|---|---|---|---|
| Không ràng buộc | +110% | 24% | 0,84 | 1,40% | 47% |
| Tối đa 2 mã/ngành | +115% | 23% | 0,86 | 1,37% | 48% |
| Tối đa 1 mã/ngành | +130% | 22% | 0,98 | 1,53% | 48% |

So theo cặp với cấu hình không ràng buộc:
- **2 mã/ngành:** lợi nhuận +7% (cao hơn ở 6/10 nhóm), MaxDD thấp hơn 4/10, Sharpe cao hơn 6/10. Gần như không có tác dụng, vì ràng buộc hiếm khi phải dùng đến. **Không đạt.**
- **1 mã/ngành:** lợi nhuận +11% (6/10), MaxDD thấp hơn ở **8/10** (−1,7 điểm), Sharpe cao hơn 6/10 (+0,08). Đạt tiêu chí MaxDD và tiêu chí lợi nhuận, nhưng trượt tiêu chí Sharpe (6/10, cần 7/10). **Không đạt.**

**Kết luận P7: KHÔNG ĐẠT.** Ràng buộc 1 mã/ngành cải thiện mọi chỉ số theo đúng hướng, nhưng mức cải thiện nhỏ và chưa đủ nhất quán theo tiêu chí đặt trước. Không nới tiêu chí sau khi đã thấy kết quả. Lý do chính là mô hình vốn đã chọn phân tán, nên rủi ro tập trung không phải vấn đề lớn của danh mục 5 mã này.

Có thể xét lại khi:
- danh mục có nhiều mã hơn;
- hoặc khi tiền ảo cho thấy danh mục thực tế dồn vào một ngành.

Nếu xét lại thì tính là lần thử mới.

### P2 – chỉ số cơ bản theo thời gian (ghi trước khi chạy, 2026-11-12)

**Dữ liệu** (`python -m src.data.fundamentals fetch`):
- **Báo cáo tài chính quý** từ VCI IQ, kèm **ngày công bố** (`publicDate`), có cho cả mã đã hủy niêm yết. Các trường dùng chung cho mọi mẫu báo cáo: lợi nhuận của cổ đông công ty mẹ, doanh thu thuần, lợi nhuận gộp, vốn chủ sở hữu, tổng tài sản. Ngân hàng không có doanh thu và lợi nhuận gộp.
- **Vốn hóa theo ngày** lấy từ dữ liệu của P1.

**Đúng thời điểm:**
- Tín hiệu ngày t chỉ dùng các báo cáo có ngày công bố **trước** ngày t. Ngày công bố được dùng là ngày của bản số liệu đang lưu (bản soát xét/kiểm toán), không phải bản sơ bộ, nên không thể dùng số liệu đã sửa trước khi nó được công bố.
- Quý thiếu ngày công bố thì giả định công bố sau 90 ngày.
- Độ trễ công bố trung vị khoảng 30 ngày sau cuối quý.

**Giả thuyết:** chỉ số định giá và chất lượng doanh nghiệp mang thông tin dài hạn mà giá và khối lượng không có. Mô hình hiện tại chỉ dùng giá và khối lượng. Chiều kỳ vọng ghi trước như sau:

| Yếu tố | Định nghĩa | Chiều kỳ vọng |
|---|---|---|
| `ep` | Lợi nhuận 4 quý gần nhất ÷ vốn hóa ngày t | + |
| `bp` | Vốn chủ sở hữu ÷ vốn hóa ngày t | + |
| `roe` | Lợi nhuận 4 quý ÷ trung bình vốn chủ sở hữu (hiện tại và 4 quý trước) | + |
| `roa` | Lợi nhuận 4 quý ÷ tổng tài sản | + |
| `gpa` | Lợi nhuận gộp 4 quý ÷ tổng tài sản (không có cho ngân hàng) | + |
| `ni_yoy_eq` | (Lợi nhuận quý gần nhất − cùng quý năm trước) ÷ vốn chủ sở hữu | + |
| `sue` | (Lợi nhuận quý gần nhất − cùng quý năm trước) ÷ độ lệch chuẩn của chênh lệch đó trong 8 quý | + |
| `rev_growth` | Doanh thu 4 quý ÷ doanh thu 4 quý trước đó − 1 | + |
| `leverage` | Tổng tài sản ÷ vốn chủ sở hữu | − |

**Quy trình:** giống P1. Dùng tập full, dữ liệu đến 30/10/2026, khoảng giữ 10 phiên.
- **Bước A:** phân tích từng yếu tố.
- **Bước B:** so `model_10` với 39 đầu vào cũ và `model_10` thêm 9 yếu tố cơ bản, trên cùng 10 nhóm seed, so theo cặp.

**Tiêu chí đạt**, đặt trước khi chạy và đã sửa theo bài học P1 (chú trọng đuôi trên). Đạt cả ba thì đưa vào tiền ảo song song dưới dạng ứng viên bản 2.0:
1. lợi nhuận của cấu hình tiền ảo (k5 R10 VN30>MA200, 10 triệu, lô chẵn) cao hơn ở ít nhất 7/10 nhóm seed, và trung vị chênh lệch > 0;
2. lợi nhuận vượt trội mỗi 10 phiên của 20% mã điểm cao nhất cao hơn ở ít nhất 7/10 nhóm;
3. chỉ số ở tiêu chí 2 (lấy trung vị qua các nhóm) cao hơn ở ít nhất 4/6 năm ngoài mẫu.

Số lần thử của P2 là 9 yếu tố ở bước A và 1 phép so sánh mô hình ở bước B.

**Kết quả P2** (`python -m src.research.fundamental_factors`, 2026-11-12):
- Báo cáo quý có cho 598 mã, tổng 19.210 quý. Chỉ 2 quý phải giả định ngày công bố.
- **Độ trễ công bố:** trung vị 30 ngày sau cuối quý; 10% chậm nhất từ 69 ngày, 1% chậm nhất từ 168 ngày. Mức này ổn định qua các năm. Vì vậy dùng số liệu quý ngay từ ngày kết thúc quý là "biết trước" khoảng một tháng.

Bước A, khoảng giữ 10 phiên:

| Yếu tố | Kỳ vọng | Độ phủ | IC trong mẫu (t) | IC ngoài mẫu (t) | Ròng/năm ngoài mẫu | Top 20% vượt TB |
|---|---|---|---|---|---|---|
| `ep` | + | 93% | 0,055 (2,9) | **0,044 (4,1)** | **6,8%** | 0,32% |
| `bp` | + | 99% | −0,007 (−0,2) | −0,007 (−0,3) | −8,5% | 0,05% |
| `roe` | + | 90% | 0,047 (1,9) | 0,035 (2,3) | 0,0% | 0,03% |
| `roa` | + | 93% | 0,028 (1,7) | 0,020 (1,3) | −1,6% | −0,03% |
| `gpa` | + | 83% | 0,032 (1,9) | 0,027 (1,5) | 2,0% | 0,11% |
| `ni_yoy_eq` | + | 91% | 0,044 (3,5) | 0,023 (2,1) | 5,1% | 0,26% |
| `sue` | + | 83% | 0,067 (3,2) | 0,031 (2,7) | 4,9% | 0,25% |
| `rev_growth` | + | 75% | 0,027 (1,0) | 0,000 (−0,5) | 0,5% | −0,12% |
| `leverage` | − | 99% | 0,020 (1,0) | 0,012 (1,2) | 4,2% | 0,19% |

**`ep` là yếu tố đơn lẻ tốt nhất từng tìm thấy trong dự án**: đúng chiều kỳ vọng, đứng vững ngoài mẫu, và còn lời sau phí. `sue` và `ni_yoy_eq` (bất ngờ lợi nhuận) cũng đúng chiều và đứng vững ngoài mẫu. `bp` không có tác dụng.

Bước B, `model_10` thêm 9 yếu tố, 10 nhóm seed, so theo cặp:
- RankIC **thấp hơn ở 10/10 nhóm** (trung vị −0,011);
- top 20% thấp hơn ở 10/10 nhóm, và thấp hơn ở 4/6 năm;
- lợi nhuận của cấu hình tiền ảo thấp hơn ở 9/10 nhóm (trung vị −59%). Chỉ R20 khá hơn (9/10), phù hợp với việc yếu tố cơ bản là tín hiệu chậm.

**Kết luận P2: KHÔNG ĐẠT** (trượt cả 3 tiêu chí). Không đưa vào tiền ảo.

**Phân tích nguyên nhân** (chỉ để giải thích, không dùng để chọn):
- Mô hình mới dựa nhiều vào yếu tố cơ bản: tương quan hạng giữa điểm và `ep` tăng từ 0,09 lên 0,34. Nhưng RankIC thấp hơn ở 8/12 nửa năm.
- Hai tín hiệu gần như độc lập (tương quan 0,09), mỗi tín hiệu có IC khoảng 0,045–0,05, nên gộp lại lẽ ra phải tốt hơn từng cái. Vấn đề nằm ở cách mô hình học.
- Giả thuyết: giá trị thô của chỉ số cơ bản không ổn định theo thời gian. Mức định giá chung của thị trường thay đổi theo chu kỳ, nên ngưỡng mà cây quyết định học trong 3 năm train mang nghĩa khác ở giai đoạn test. Các đặc trưng giá hiện có (lợi nhuận, tỉ lệ so với MA) ổn định hơn nhiều.

**Bài học:** một yếu tố tốt khi đứng riêng chưa chắc làm mô hình tốt hơn. Cách đưa yếu tố vào mô hình (chuẩn hóa thế nào) quan trọng ngang với bản thân yếu tố.

### P2b – đưa yếu tố cơ bản vào đúng cách (ghi trước khi chạy, 2026-11-12)

**Giả thuyết:** P2 hỏng vì giá trị thô của chỉ số cơ bản thay đổi theo chu kỳ thị trường, nên ngưỡng mà cây quyết định học được không dùng lại được ở giai đoạn sau. Nếu chỉ dùng **thứ hạng trong ngày** thì không còn vấn đề này. Có hai lần thử:
1. **Xếp hạng:** đưa 9 yếu tố cơ bản vào `model_10` dưới dạng thứ hạng phần trăm trong từng ngày (thay cho giá trị thô). Train lại trên cùng 10 nhóm seed.
2. **Kết hợp tuyến tính, không train:** điểm = hạng trong ngày của điểm `model_10` cũ + 0,5 × hạng trong ngày của `ep`. Mã thiếu `ep` nhận hạng trung tính 0,5. Trọng số 0,5 được chọn trước, không dò.

**Tiêu chí đạt:** giống P2, so theo cặp với `model_10` cũ trên cùng 10 nhóm seed:
1. lợi nhuận của cấu hình tiền ảo cao hơn ở ít nhất 7/10 nhóm, và trung vị chênh lệch > 0;
2. top 20% vượt trung bình cao hơn ở ít nhất 7/10 nhóm;
3. top 20% cao hơn ở ít nhất 4/6 năm.

Nếu cả hai biến thể cùng đạt, chọn biến thể đơn giản hơn (kết hợp tuyến tính). Tổng số lần thử của P2 và P2b là 9 yếu tố cộng 3 phép so sánh mô hình.

**Kết quả P2b** (`python -m src.research.p2b`, 2026-11-12), so theo cặp với `model_10` cũ trên 10 nhóm seed:

| | Xếp hạng trong ngày (train lại) | Kết hợp tuyến tính với `ep` |
|---|---|---|
| RankIC cao hơn | 0/10 (−0,012) | **10/10 (+0,009)** |
| Top 20% cao hơn | 0/10 (−0,15%) | 8/10 (+0,017%, rất nhỏ) |
| Top 20% cao hơn theo năm | 2/6 | 3/6 (năm 2021 giảm mạnh, 2024 tăng) |
| Lợi nhuận k5 R10 VN30 cao hơn | 1/10 (−65%) | 5/10 (−4%) |
| k5 R20 VN30 cao hơn | 9/10 (+14%) | 7/10 (+4%) |
| Tiêu chí | không đạt cả 3 | đạt 1/3 |

**Kết luận P2b: KHÔNG ĐẠT.**
1. **Giả thuyết "do giá trị thô không ổn định" bị bác bỏ.** Dùng thứ hạng trong ngày cho kết quả tệ y như dùng giá trị thô. Vấn đề nằm ở chỗ khác: cách LightGBM học từ đặc trưng thay đổi chậm. Chỉ số cơ bản gần như cố định suốt một quý, nên rất có thể mô hình dùng chúng như "chứng minh thư" của từng mã để học thuộc mã nào đã tốt trong 3 năm train. Giả thuyết này chưa được kiểm tra.
2. **Kết hợp tuyến tính** làm tăng RankIC một cách nhất quán (10/10), nhưng phần tăng nằm ở giữa và đáy của bảng xếp hạng. Top 20% gần như không đổi, và lợi nhuận danh mục 5 mã cũng không đổi. Đây là cùng hiện tượng đã thấy ở P1.
3. **Có một điểm nhất quán qua P2 và P2b:** thêm chỉ số cơ bản luôn giúp danh mục **R20** (9/10 nhóm ở P2 và ở P2b xếp hạng). Điều này phù hợp với việc chỉ số cơ bản là tín hiệu chậm, trong khi mô hình đang được train cho khoảng giữ 10 phiên. Nếu làm tiếp, hướng hợp lý là **mô hình riêng cho khoảng giữ 20 phiên trở lên** có thêm chỉ số cơ bản. Đó sẽ là một lần thử mới, phải ghi trước.

Số lần thử của giai đoạn 2.0 đến nay: P3 (3 biến thể), công cụ phân phối (5 cấu hình), P1 (11 yếu tố + 1 phép so sánh), P7 (2), P2 (9 yếu tố + 1), P2b (2). Với chừng ấy lần thử, một kết quả "đạt" đơn lẻ trong tương lai cần được xem xét với độ hoài nghi tương ứng.
