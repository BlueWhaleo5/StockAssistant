# Chương 9. Từ tín hiệu đến danh mục: xây danh mục và quản trị rủi ro

Một tín hiệu tốt chưa phải là lợi nhuận. Giữa hai thứ là **cách xây danh mục**: giữ bao nhiêu mã, đổi bao lâu một lần, đổi bao nhiêu, khi nào đứng ngoài thị trường, vốn bao nhiêu. Chương này cho thấy những lựa chọn đó ảnh hưởng đến kết quả nhiều không kém bản thân tín hiệu.

## 9.1 Top-k, vùng đệm và TopkDropout

Cách đơn giản nhất: mỗi kỳ mua k mã điểm cao nhất, chia đều vốn. Vấn đề: thứ hạng thay đổi liên tục, nên danh mục bị đổi rất nhiều, và mỗi lần đổi tốn 0,4%.

Qlib dùng chiến lược **TopkDropout**: giữ k mã, mỗi kỳ chỉ bỏ vài mã tệ nhất và thay bằng mã tốt nhất chưa có. StockAssistant dùng một biến thể với **vùng đệm (buffer)**:

1. Mỗi R phiên, xếp hạng lại toàn bộ tập mã.
2. Mã đang giữ **vẫn được giữ** nếu còn nằm trong top k × hệ số đệm (ví dụ top 10 khi k = 5, đệm 2).
3. Chỉ bán mã rơi ra ngoài vùng đệm, rồi mua mã đầu bảng chưa có cho đủ k.

Ý tưởng: một mã tụt từ hạng 3 xuống hạng 7 vẫn còn tốt. Bán nó để mua mã hạng 5 tốn 0,4% chi phí mà lợi ích gần như bằng 0.

## 9.2 Ảnh hưởng của từng tham số

Lưới R3 chạy 270 cấu hình: 5 tín hiệu × k ∈ {1, 5, 10} × R ∈ {5, 10, 20} × đệm ∈ {1, 2} × 3 lớp rủi ro. Vốn 2 triệu, trượt giá lô lẻ 0,2%. Lấy trung vị trên mọi tín hiệu để thấy tác dụng riêng của từng tham số:

{{fig:params|<b>Hình 9.1.</b> Trung vị tổng lợi nhuận ngoài mẫu theo từng tham số (vốn 2 triệu, lô lẻ). Đổi mã mỗi tuần (R = 5) cho trung vị âm vì phí khoảng 14,8% mỗi năm. Vùng đệm 2 và lớp rủi ro đều cải thiện rõ rệt.}}

| Tham số | Kết luận | Ghi chú |
|---|---|---|
| k = 1 | Không dùng | Các con số lớn nhất (+290% đến +414%) đều từ k = 1, nhưng sụt giảm 21–55%, Deflated Sharpe 0,22–0,46: may rủi của một mã |
| R = 5 phiên | Không dùng với vốn nhỏ | Phí khoảng 14,8% mỗi năm |
| Đệm 2 | Luôn dùng | Trung vị 29,5% so với 11,7% |
| Lớp rủi ro | Gần như luôn có lợi | MaxDD trung vị từ 61% xuống 36–38% |

## 9.3 Vòng quay và chi phí: số liệu thật

Chạy riêng tín hiệu `model_10`, vốn 10 triệu, chỉ lô chẵn, có lớp rủi ro VN30 > MA200, k = 5 (Bài 9.2):

| R (phiên) | Đệm | Tổng lợi nhuận | Vòng quay mỗi năm | Chi phí mỗi năm |
|---|---|---|---|---|
| 5 | 1 | +243,4% | 20,0 lần | 8,1% |
| 5 | 2 | +212,0% | 15,5 lần | 6,2% |
| 10 | 1 | +162,3% | 11,9 lần | 4,8% |
| **10** | **2** | **+154,6%** | **10,5 lần** | **4,2%** |
| 20 | 1 | +76,4% | 7,6 lần | 3,1% |
| 20 | 2 | +126,3% | 7,2 lần | 2,9% |

Vòng quay 10 lần mỗi năm nghĩa là tổng giá trị mua bằng 10 lần giá trị danh mục trung bình. Vùng đệm giảm vòng quay ở mọi R: 23% khi R = 5, 12% khi R = 10, 5% khi R = 20. Đổi càng thưa, vùng đệm càng ít việc để làm. Dòng in đậm là cấu hình đang chạy tiền ảo.

## 9.4 Cái bẫy: "R = 5 tốt nhất, sao không đổi sang?"

Bảng trên cho thấy R = 5 lãi nhiều nhất. Rất dễ muốn đổi cấu hình tiền ảo sang R = 5. **Không nên**, vì bốn lý do:

1. **Đây là chọn sau khi nhìn.** Họ cấu hình được khai báo trước là R ∈ {10, 20}. Chọn R = 5 bây giờ là thêm lần thử và dùng giai đoạn ngoài mẫu để chọn (Chương 5, Chương 7).
2. **R = 5 nhạy nhất với chi phí.** Chi phí 8,1% mỗi năm, gấp đôi R = 10. Trên lưới 2 triệu có lô lẻ, R = 5 cho trung vị −8,5%. Chỉ cần trượt giá thật cao hơn giả định một chút là lợi thế biến mất.
3. **Khoảng cách nằm trong vùng nhiễu.** Danh mục ngẫu nhiên cùng cấu hình dao động từ −27% đến +50%. Chênh lệch giữa +243% và +155% trên một giai đoạn duy nhất là bằng chứng yếu.
4. **Có cách kiểm tra hợp lệ:** thêm một danh mục ảo "bóng" với R = 5 từ hôm nay, viết trước tiêu chí so sánh, và để dữ liệu mới quyết định sau 3 tháng.

:::luu-y
**Cập nhật 11/2026.** Công cụ phân phối (Chương 14) chạy lại cấu hình này trên mười mô hình train với mười nhóm seed khác nhau. Cấu hình đang chạy cho +59% đến +187% tùy mô hình, nên lý do số 3 ở trên còn mạnh hơn dự đoán. R = 5 hơn R = 10 ở 9/10 mô hình (p = 0,02), nên lợi thế không phải do may mắn với seed; nhưng vì R = 5 được chọn sau khi nhìn đúng giai đoạn dữ liệu này, kết luận vẫn chờ danh mục bóng `model_10_r5` chạy bằng dữ liệu mới.
:::

:::bai-hoc
**Kết quả đẹp trên dữ liệu đã nhìn là giả thuyết, không phải kết luận.** Cách biến nó thành kết luận là kiểm tra trên dữ liệu mới với tiêu chí viết trước. Khi tiền ảo đang chạy, thêm danh mục bóng thì rẻ; sửa cấu hình chính thì phá hỏng phép thử.
:::

## 9.5 Định luật cơ bản của quản lý chủ động

Grinold và Kahn đưa ra một công thức gần đúng nổi tiếng:

:::cong-thuc
<div class="f">IR ≈ IC × √BR &nbsp;&nbsp;·&nbsp;&nbsp; bản đầy đủ hơn (Clarke, de Silva, Thorley): IR ≈ TC × IC × √BR</div>

IR là tỷ lệ thông tin (lợi nhuận vượt mốc / độ lệch của phần vượt), BR (breadth) là số lần đặt cược độc lập mỗi năm, TC (transfer coefficient) là mức độ danh mục thực tế phản ánh được tín hiệu.
:::

Thử với số của dự án: IC 0,044; 360 mã, xét lại 25 lần mỗi năm → BR "danh nghĩa" = 9.000 → IR ≈ 0,044 × √9.000 ≈ **4,2**. Thực tế Sharpe của danh mục chỉ khoảng 1. Khoảng cách đến từ:

- **Các lần đặt cược không độc lập:** cổ phiếu cùng ngành, cùng thị trường biến động cùng nhau.
- **TC rất thấp:** danh mục chỉ mua 5 mã đầu bảng, bỏ qua thông tin của 355 mã còn lại, không bán khống được.
- **Chi phí** và **lớp rủi ro** (đứng ngoài thị trường nhiều tháng).

Bài học kép: (1) định luật giải thích vì sao IC 0,04 vẫn có giá trị: nhờ áp lên rất nhiều mã, rất nhiều lần; (2) nó cũng cho thấy danh mục tập trung **lãng phí** phần lớn tín hiệu. Với vốn lớn hơn, nhiều mã hơn và có công cụ phòng hộ, cùng một tín hiệu sẽ cho kết quả ổn định hơn.

## 9.6 Lớp rủi ro: khi nào đứng ngoài

Lớp rủi ro không cố dự báo thị trường; nó chỉ tránh những giai đoạn giảm kéo dài:

- **VN30 > MA200:** chỉ có tiền trong thị trường khi VN30 trên đường trung bình 200 phiên.
- **Độ rộng > 50%:** chỉ có tiền khi trên 50% số mã HOSE nằm trên MA20 của chúng.

Trên lưới R3, trung vị tổng lợi nhuận từ 5,0% (không có lớp rủi ro, MaxDD 61%) lên 22,7% (VN30 > MA200, MaxDD 38%) và 26,3% (độ rộng, MaxDD 36%). Cái giá là bỏ lỡ một phần nhịp hồi đầu tiên sau đáy, và bị "quất" (vào ra liên tục) khi thị trường đi ngang quanh đường trung bình.

:::du-an
Ngày bắt đầu tiền ảo (02/11/2026), VN30 đang dưới MA200, nên `model_10` giữ 100% tiền mặt. Đây chính là lớp rủi ro đang làm việc của nó. Hệ quả cho việc đánh giá được bàn ở Chương 10.
:::

## 9.7 Quy mô vốn quyết định nhiều hơn bạn nghĩ

{{fig:capital|<b>Hình 9.2.</b> Cùng họ cấu hình `model_10` (12 cấu hình), chỉ mua lô chẵn, không trượt giá lô lẻ. Với 2 triệu, danh mục gần như không mua được gì (trung bình 0,4 mã). Từ 10 triệu, phí còn 3–6% mỗi năm và cả 12 cấu hình đều thắng VN30.}}

| Vốn | Tổng (trung vị) | Thắng VN30 | MaxDD trung vị | Số mã giữ TB | Thắng danh mục ngẫu nhiên |
|---|---|---|---|---|---|
| 2 triệu | +4,8% | 1/12 | 6% (gần như không mua được) | 0,4 | 75% |
| 10 triệu | +147% | 12/12 | 21% | 5,3 | 100% |
| 30 triệu | +114% | 12/12 | 22% | 5,4 | 100% |
| 100 triệu | +119% | 12/12 | 27% | 5,4 | 100% |

Với vốn nhỏ có hai lựa chọn, đều tệ: mua lô lẻ và trả trượt giá, hoặc chỉ mua mã rẻ vừa một lô và để tiền nằm yên. Tăng vốn lên 10 triệu giải quyết phần lớn vấn đề. Tăng tiếp không làm kết quả tốt hơn, vì nút thắt lúc đó là chất lượng tín hiệu.

## 9.8 Thắng VN30, nhưng thắng ở đâu?

{{fig:yearly|<b>Hình 9.3.</b> Trung vị của họ `model_10` (vốn 10 triệu) so với VN30 theo năm. Phần thắng gần như đến hết từ 2021–2022. Từ 2024, VN30 tăng nhờ vài mã vốn hoá rất lớn mà danh mục không nắm.}}

Họ `model_10` thắng VN30 ở 3/6 năm (2021, 2022, 2023 sát nút) và thua 2024, 2025, 2026. Vì sao?

- VN30 tính theo vốn hoá, nên một nhóm nhỏ mã rất lớn có thể kéo cả chỉ số.
- Tập mã nghiên cứu chủ yếu là mã vừa và nhỏ. Chia đều vốn vào **50 mã thanh khoản cao nhất**, chưa tính phí, chỉ được **+3,4%** trong khi VN30 +51,3%.
- Giới hạn mô hình vào 50 mã lớn cũng không giúp: kết quả từ −30% đến +25%, thua VN30 ở 5–6/6 năm.

Muốn bám VN30 đúng cách cần **dữ liệu vốn hoá theo thời gian** để biết tỷ trọng thật của từng mã, và ban đầu dự án chưa có (dự án mở rộng P2; vốn hoá theo ngày nay đã lấy được từ VCI IQ, xem Chương 14).

## 9.9 Các thước đo rủi ro nên theo dõi

| Rủi ro | Câu hỏi | Trong dự án |
|---|---|---|
| Sụt giảm | Lỗ lớn nhất từ đỉnh? | MaxDD 17–31% (có lớp rủi ro, vốn ≥ 10 triệu) |
| Tập trung | Một mã sập thì mất bao nhiêu? | 5 mã chia đều: mỗi mã 20% danh mục |
| Ngành | Các mã có cùng ngành không? | Đã thử giới hạn ngành (P7, Chương 14): chưa đạt tiêu chí nên chưa dùng |
| Thị trường (beta) | Danh mục đi theo VN30 bao nhiêu? | Chưa đo; nên thêm vào báo cáo |
| Thanh khoản | Bán hết mất bao lâu? | Tập mã ≥ 1 tỷ đồng/phiên, lệnh vài triệu: không đáng kể |
| Kẹt sàn | Không bán được khi sàn liên tiếp | Đếm `stuck_sell_days`; cảnh báo giảm cho mã đang giữ |

## 9.10 Kết luận nghiên cứu và khuyến nghị cho vốn nhỏ

1. **Có khả năng chọn mã thật, nhưng nhỏ:** RankIC khoảng 0,04, dương mọi năm.
2. **Với 2 triệu, chưa biến được lợi thế đó thành lợi nhuận đáng tin hơn mua giữ:** phí và trượt giá lô lẻ chiếm 6–11% mỗi năm; phần thắng tập trung vào 2021–2022; Deflated Sharpe ≤ 0,46.
3. **Những điều chắc chắn:** không giữ 1 mã; không đổi mã mỗi tuần; dùng vùng đệm; lớp rủi ro gần như luôn có lợi; không mua đuổi đột biến; đảo chiều ngắn hạn có thật nhưng phí ăn hết.
4. **Cốt lõi cho vốn nhỏ:** mua giữ ETF VN30, có thể thêm lớp rủi ro. Chọn mã chỉ chạy bằng tiền ảo cho đến khi đo được trượt giá thật ≤ 0,2% và tiền ảo theo kịp mô phỏng.

:::phong-van
"Tín hiệu của bạn có IC 0,04. Bạn xây danh mục thế nào?" Trả lời tốt đi qua: số mã (đủ nhiều để giảm may rủi, đủ ít để chi phí và lô chẵn còn hợp lý), tần suất xét lại (theo độ dài dự báo của tín hiệu, ở đây 10 phiên), vùng đệm để giảm vòng quay, lớp rủi ro thị trường, giới hạn tỷ trọng và ngành, và cách đo chi phí thật. Nêu thêm định luật cơ bản để giải thích đánh đổi giữa tập trung và độ rộng.
:::

## 9.11 Bài tập chương 9

:::bai-tap
**Bài 9.1.** Mô phỏng tay: k = 2, đệm 2. Kỳ trước giữ A, B. Kỳ này xếp hạng là C, A, D, B, E. Danh mục mới là gì? Làm lại với đệm 1. Bao nhiêu lệnh được tiết kiệm?

**Bài 9.2 [code].** Chạy `bt09_xay_danh_muc.py`. Với mỗi dòng, nhân vòng quay mỗi năm với chi phí một vòng (phí mua 0,15%; phí bán 0,15% + thuế 0,1%) và so với cột chi phí mỗi năm. Vì sao hai con số gần nhau nhưng không bằng nhau?

**Bài 9.3.** Dùng định luật cơ bản: IC = 0,044, 360 mã, xét lại 25 lần mỗi năm. Tính IR danh nghĩa. Ước lượng TC cần có để IR thực tế bằng 1. Nêu ba lý do khiến TC thấp.

**Bài 9.4 [code].** Phần cuối của `bt09_xay_danh_muc.py` in Deflated Sharpe theo số lần thử. Với Sharpe ngày 0,066 và khoảng 1.400 phiên, ước lượng **số cấu hình tối đa** bạn được phép thử mà Deflated Sharpe vẫn ≥ 0,95.

**Bài 9.5.** Viết kế hoạch cho một danh mục ảo "bóng" với R = 5: cấu hình, thời gian chạy, chỉ số so sánh, và tiêu chí **viết trước** để quyết định có đổi cấu hình chính hay không.

**Bài 9.6.** Vì sao VN30 thắng danh mục đều trọng số của toàn tập mã trong 2024–2025? Điều đó nói gì về việc so sánh một danh mục đều trọng số với một chỉ số tính theo vốn hoá?
:::
