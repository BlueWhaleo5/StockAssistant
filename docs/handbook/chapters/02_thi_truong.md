# Chương 2. Thị trường chứng khoán Việt Nam dưới góc nhìn định lượng

Một mô hình chỉ tốt bằng mức độ nó hiểu luật chơi. Chương này đi qua những luật của HOSE có ảnh hưởng trực tiếp đến backtest: giờ giao dịch, biên độ, bước giá, lô, thanh toán, chi phí, sự kiện doanh nghiệp. Với mỗi luật, ta xem nó được mô phỏng thế nào trong StockAssistant.

:::luu-y
Quy định giao dịch thay đổi theo thời gian. Các con số dưới đây là quy định phổ biến khi soạn tài liệu. Trước khi dùng tiền thật, hãy kiểm tra lại trên website của HOSE và công ty chứng khoán của bạn.
:::

## 2.1 Phiên giao dịch và giá mở cửa

| Thời gian | Phiên | Ý nghĩa với định lượng |
|---|---|---|
| 9:00 – 9:15 | Khớp lệnh định kỳ mở cửa (ATO) | Tạo ra **giá mở cửa**: mức giá mà mọi tín hiệu tính từ hôm qua có thể khớp |
| 9:15 – 11:30 | Khớp lệnh liên tục | Giá thay đổi liên tục, có trượt giá |
| 11:30 – 13:00 | Nghỉ trưa | |
| 13:00 – 14:30 | Khớp lệnh liên tục | |
| 14:30 – 14:45 | Khớp lệnh định kỳ đóng cửa (ATC) | Tạo ra **giá đóng cửa**: giá dùng để tính đặc trưng và định giá danh mục |
| đến 15:00 | Giao dịch thoả thuận | Không ảnh hưởng giá khớp lệnh |

Hệ quả quan trọng nhất: **tín hiệu dùng giá đóng cửa ngày t thì không thể khớp ở chính giá đó.** Khi dữ liệu phiên t chốt xong (sau 15:00), sớm nhất bạn chỉ đặt lệnh được cho phiên ATO ngày t+1. Đây là lý do mọi mô phỏng trong dự án khớp ở giá mở cửa phiên sau, và lý do nhãn được đổi từ "đóng cửa → đóng cửa" sang "mở cửa → mở cửa" (Chương 6).

:::du-an
`config/settings.yaml` có `paper.data_ready_hour: 15`. Hàm `cutoff()` trong `src/paper/live.py` coi dữ liệu hôm nay chưa chốt nếu chạy trước 15:00. Lần chạy bù lúc 10:29 ngày 03/11/2026 được ghi `skipped` vì lý do này: đó là hành vi đúng, không phải lỗi.
:::

## 2.2 Biên độ, giá trần, giá sàn và bước giá

- **Giá tham chiếu** thường là giá đóng cửa phiên trước (đã điều chỉnh nếu có sự kiện quyền).
- **Biên độ** cổ phiếu HOSE: ±7% so với giá tham chiếu. Ngày đầu niêm yết hoặc giao dịch lại sau thời gian dài: ±20%.
- **Giá trần** = tham chiếu × 1,07, làm tròn **xuống** theo bước giá. **Giá sàn** = tham chiếu × 0,93, làm tròn **lên**.
- **Bước giá** cổ phiếu: 10 đồng (giá dưới 10.000), 50 đồng (10.000 – 49.950), 100 đồng (từ 50.000). Chứng chỉ quỹ ETF: 10 đồng.

Với định lượng, điều đáng lo nhất là **trần hoặc sàn "khoá" cả phiên**: giá mở cửa, cao nhất, thấp nhất và đóng cửa đều bằng giá trần (hoặc sàn). Khi đó gần như không mua được (mọi người cùng muốn mua) hoặc không bán được. Một backtest cho phép mua mã đang khoá trần là backtest nói dối.

:::du-an
`src/research/portfolio.py` (hàm `simulate_topk`) và `src/paper/engine.py` (lớp `Book`) dùng cùng một luật:
- **không mua** nếu giá thấp nhất của phiên ≥ giá tham chiếu × (1 + 6,5%), tức trần cả phiên;
- **không bán** nếu giá cao nhất của phiên ≤ giá tham chiếu × (1 − 6,5%), tức sàn cả phiên; lệnh bán dời sang phiên sau và được đếm vào `stuck_sell_days`.

Ngưỡng 6,5% (hằng số `LIMIT_HIT` trong `src/features/build.py`) thấp hơn 7% một chút để bù sai số làm tròn bước giá.
:::

:::loi Thiếu giá tham chiếu khi xét khoá sàn
**Triệu chứng.** Ở phiên đầu tiên của một mã trong sổ lệnh ảo, chưa có giá đóng cửa phiên trước, nên phép so sánh "giá cao nhất ≤ tham chiếu × 0,935" không có nghĩa.

**Nguyên nhân gốc.** So sánh với giá trị trống (NaN hoặc None) không cho kết quả đúng: với NaN, mọi phép so sánh đều trả về False; với None thì Python báo lỗi.

**Cách sửa.** Kiểm tra rõ ràng "có giá tham chiếu hay không" trước khi xét khoá trần/sàn: `q.prev_close is not None and q.high <= q.prev_close * (1 - LIMIT_HIT)`.

**Phòng ngừa.** Viết test cho trường hợp biên (phiên đầu, mã mới niêm yết, mã thiếu phiên). `tests/test_paper.py` sinh dữ liệu có cả phiên trần/sàn khoá và phiên khối lượng 0.
:::

Dữ liệu lịch sử còn một bẫy: 87 mã có biến động ngày vượt ±7%, tập trung ở 2018–2022. Đó là các mã từng giao dịch trên UPCoM (±15%) hoặc HNX (±10%) trước khi chuyển lên HOSE. Đặc trưng "chuỗi phiên tăng trần" dùng ngưỡng 6,5% của HOSE nên đếm nhầm vài phiên ở giai đoạn đó. Dự án ghi nhận đây là hạn chế đã biết, không cố sửa vì ảnh hưởng nhỏ.

## 2.3 Lô chẵn, lô lẻ và bài toán vốn nhỏ

- **Lô chẵn** trên HOSE là bội số của 100 cổ phiếu. **Lô lẻ** (1–99 cổ phiếu) khớp riêng, thanh khoản kém hơn nhiều và giá khớp thường bất lợi hơn.
- Với 2 triệu đồng, một lô chẵn chỉ mua được mã có giá ≤ 20.000 đồng. Ngày 02/11/2026 có 251/408 mã như vậy, nhưng chỉ 108 mã vừa rẻ, vừa đủ thanh khoản, vừa ở trạng thái bình thường.
- Muốn chia vốn cho nhiều mã thì phải mua lô lẻ, và trả thêm một khoản **trượt giá lô lẻ** khó đo trước.

:::du-an
`simulate_topk` có hai chế độ:
- `odd_lot=True`: cho mua lô lẻ, cộng thêm `odd_slippage` (mặc định 0,2%) **chỉ cho phần lẻ** của lệnh;
- `odd_lot=False`: làm tròn xuống bội số 100.

Nghiên cứu chạy cả 0%, 0,2% và 0,5%. Kết quả nhạy cảm đến mức chỉ cần trượt giá 0,5% là gần như mất hết phần thắng VN30 (Chương 9). Đó là lý do tiền ảo chạy với 10 triệu và chỉ lô chẵn.
:::

Khi tính số cổ phiếu được mua, nhớ chừa tiền phí. Với 5 triệu cho một mã giá 25.000 đồng và phí mua 0,15%: 5.000.000 / (25.000 × 1,0015) = 199,7 → 199 cổ phiếu → làm tròn lô chẵn còn **100** cổ phiếu, chứ không phải 200. Test `test_round_lots_and_t2` trong `tests/test_paper.py` khẳng định đúng phép tính này.

## 2.4 Thanh toán T+2

Cổ phiếu mua ngày T về tài khoản vào ngày T+2. Theo quy định phổ biến hiện nay, cổ phiếu về khoảng trưa T+2, nên sớm nhất bán được ở phiên chiều T+2. Trong mô phỏng:

- `costs.min_hold_days: 2`: mã mua ở phiên i chỉ được bán từ phiên i+2.
- Lệnh bán khớp ở **giá mở cửa** phiên i+2.

Đây là một xấp xỉ **hơi lạc quan**: thực tế bạn bán ở phiên chiều T+2 hoặc sáng T+3. Ảnh hưởng nhỏ vì danh mục giữ mã ít nhất 10 phiên. Nhưng một chiến lược lướt sóng 2–3 phiên sẽ bị ảnh hưởng nặng. Bài 2.4 yêu cầu bạn ước lượng mức chênh này.

## 2.5 Chi phí giao dịch

| Khoản | Mức trong dự án | Ghi chú |
|---|---|---|
| Phí môi giới mỗi chiều | 0,15% (`costs.fee_per_side`) | Tuỳ công ty chứng khoán: từ khoảng 0,03% đến 0,35% |
| Thuế bán | 0,1% giá trị bán (`costs.sell_tax`) | Thuế thu nhập cá nhân, thu cả khi bán lỗ |
| Trượt giá | 0 với lô chẵn; 0,2% phần lô lẻ | Lệnh nhỏ, mã thanh khoản ≥ 1 tỷ/phiên |
| **Một vòng mua + bán** | **≈ 0,40%** | 0,15% + 0,15% + 0,1% |

Chi phí một vòng trông nhỏ, nhưng nhân với số vòng mỗi năm thì rất lớn:

:::cong-thuc Lực cản của chi phí
<div class="f">chi phí mỗi năm ≈ vòng quay mỗi năm × chi phí mỗi vòng</div>

Đổi toàn bộ danh mục mỗi tuần (khoảng 50 vòng/năm) × 0,4% ≈ **20% mỗi năm**. Gần như không tín hiệu nào trên HOSE vượt được mức này.
:::

{{fig:hold_cost|<b>Hình 2.1.</b> Lợi nhuận trung bình sau phí của một vòng mua bán, chọn một mã an toàn bất kỳ (Giai đoạn 2.5). Giữ càng lâu, phần lợi nhuận tự nhiên của thị trường càng lớn so với 0,4% chi phí cố định.}}

:::bai-hoc
Trên thị trường có chi phí 0,4% mỗi vòng, **tần suất giao dịch là một tham số rủi ro**, không chỉ là chi tiết kỹ thuật. Câu hỏi đầu tiên với mọi chiến lược: "nó đổi bao nhiêu phần danh mục mỗi năm, và tín hiệu có đủ mạnh để trả phí không?"
:::

## 2.6 Sự kiện doanh nghiệp và giá điều chỉnh

Khi doanh nghiệp chia cổ tức hoặc tách cổ phiếu, giá tham chiếu ngày giao dịch không hưởng quyền bị điều chỉnh xuống. Nếu không điều chỉnh dữ liệu quá khứ, chuỗi giá sẽ có một "cú rơi" giả.

:::cong-thuc Điều chỉnh giá tham chiếu (dạng đơn giản)
<div class="f">Cổ tức tiền D: P<sub>mới</sub> = P − D &nbsp;&nbsp;·&nbsp;&nbsp; Cổ tức cổ phiếu hoặc thưởng tỷ lệ a: P<sub>mới</sub> = P / (1 + a)</div>

Ví dụ: đóng cửa 30.000 đồng trước ngày không hưởng quyền nhận cổ tức cổ phiếu 20% → tham chiếu mới = 30.000 / 1,2 = 25.000 đồng. Dữ liệu điều chỉnh nhân **toàn bộ giá quá khứ** với 25.000 / 30.000 để chuỗi lợi nhuận liền mạch.
:::

Giá điều chỉnh đúng cho việc **tính lợi nhuận**, nhưng sai cho việc **tính tiền**. Giá quá khứ đã điều chỉnh thấp hơn giá thật đã giao dịch, nên trong backtest, điều kiện "giá ≤ 20.000 đồng để mua được một lô" chỉ là gần đúng: mã từng chia cổ tức cổ phiếu trông rẻ hơn thực tế ở quá khứ.

:::du-an
`src/data/fetch.py` (hàm `update_symbol`) tải lại 10 ngày gần nhất (`OVERLAP_DAYS`) để ghi đè phần có thể chưa chốt, rồi so giá phần chồng lấn với dữ liệu cũ. Nếu lệch quá 1% (`ADJUST_TOLERANCE`), nguồn đã điều chỉnh lại lịch sử (vừa có sự kiện quyền), nên hệ thống **tự tải lại toàn bộ lịch sử** của mã đó. Log hằng ngày có những dòng như `PC1: giá chồng lấn lệch 13.1% … tải lại toàn bộ lịch sử`. Đây là hành vi đúng.
:::

## 2.7 Trạng thái mã, VN30 và ETF

- **Trạng thái:** bình thường, cảnh báo, kiểm soát, hạn chế giao dịch, tạm ngừng. Mã bị cảnh báo hay kiểm soát thường có vấn đề về báo cáo tài chính hoặc thua lỗ. Dự án không bao giờ gợi ý mua các mã này (`universe.exclude_status`).
- **VN30:** rổ 30 cổ phiếu vốn hoá và thanh khoản lớn trên HOSE, xét lại định kỳ nửa năm một lần, tính theo vốn hoá điều chỉnh tự do chuyển nhượng. Vì tính theo vốn hoá, VN30 có thể tăng mạnh nhờ vài mã rất lớn trong khi phần đông cổ phiếu đi ngang (Chương 9).
- **ETF FUEKIV30:** quỹ mô phỏng VN30, mua bán như cổ phiếu. Một lô 100 chứng chỉ quỹ khoảng 1,25 triệu đồng. Giá quỹ tính cả cổ tức tái đầu tư, nên tăng nhiều hơn chỉ số giá VN30.

:::du-an
Trạng thái chỉ là **ảnh chụp hiện tại** (VCI `price/symbols/getList`), không có lịch sử. Vì vậy trạng thái chỉ dùng cho gợi ý hằng ngày, **không dùng trong backtest**. Dùng trạng thái hôm nay để lọc mã trong quá khứ là một dạng nhìn trước tương lai.
:::

## 2.8 Đặc thù của HOSE với nhà định lượng

1. **Nhà đầu tư cá nhân chiếm phần lớn giá trị giao dịch.** Thị trường dễ có hiệu ứng đám đông: đột biến dòng tiền, mua đuổi, bán tháo. Ý tưởng "đi ngược đám đông" có cơ sở, nhưng chi phí thường ăn hết (Chương 5).
2. **Không bán khống được với nhà đầu tư cá nhân.** Mọi chiến lược trong dự án là **chỉ mua (long-only)**. Tín hiệu "mã này sẽ giảm" chỉ có ích để tránh hoặc bán mã đang giữ. Vì vậy dự án đo "lợi nhuận nhóm tốt nhất sau phí" chứ không đo "nhóm 5 trừ nhóm 1" như các bài báo ở Mỹ.
3. **Mã nhỏ có thể bị làm giá.** Ví dụ trong dữ liệu: DAT năm 2020 tăng trần 39 phiên liên tiếp với khối lượng chỉ 10–1.000 cổ phiếu mỗi phiên, rồi giảm sàn. Bộ lọc thanh khoản (giá trị giao dịch trung bình 20 phiên ≥ 1 tỷ đồng) loại được kiểu này.
4. **Phái sinh VN30F** cho phép phòng hộ rủi ro thị trường khi vốn lớn hơn. Đây là hướng mở rộng, nằm ngoài phạm vi hiện tại.

## 2.9 Bài tập chương 2

:::bai-tap
**Bài 2.1.** Giá tham chiếu 23.450 đồng. Tính giá trần, giá sàn trên HOSE. Làm lại với giá tham chiếu 9.980 đồng, để ý bước giá thay đổi khi giá vượt 10.000.

**Bài 2.2.** Bạn mua 10 triệu đồng cổ phiếu rồi bán ở đúng giá đó. Tính tổng phí và thuế theo cấu hình của dự án. Nếu chiến lược đổi toàn bộ danh mục 25 lần mỗi năm thì chi phí mỗi năm khoảng bao nhiêu phần trăm vốn? Đối chiếu với con số "R = 5 phiên → phí 14,8% mỗi năm" ở Chương 9.

**Bài 2.3.** Vốn 10 triệu chia đều cho 2 mã giá 25.000 và 60.000 đồng, phí mua 0,15%, chỉ lô chẵn. Mỗi mã mua được bao nhiêu cổ phiếu? Còn lại bao nhiêu tiền mặt? Đọc `test_round_lots_and_t2` để kiểm tra.

**Bài 2.4.** Mô phỏng cho bán ở giá mở cửa T+2, thực tế chỉ bán được từ phiên chiều T+2. Hãy đề xuất cách ước lượng sai số này bằng dữ liệu ngày (gợi ý: so giá mở cửa T+2 với giá đóng cửa T+2 hoặc giá mở cửa T+3 trên các lệnh bán của backtest). Với chiến lược xét lại mỗi 10 phiên, khi nào luật T+2 thật sự "cắn"?

**Bài 2.5.** Một mã đóng cửa 30.000 đồng, hôm sau giao dịch không hưởng quyền cổ tức cổ phiếu 20%. Tính giá tham chiếu mới. Vì sao một bộ lọc "giá ≤ 20.000 đồng" chạy trên giá điều chỉnh của năm 2019 có thể chọn nhầm mã mà khi đó bạn không mua nổi một lô?
:::
