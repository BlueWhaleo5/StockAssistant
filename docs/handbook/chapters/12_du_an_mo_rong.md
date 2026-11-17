# Chương 12. Dự án mở rộng

**Cập nhật 17/11/2026.** P1, P2, P3 và P7 (phần ràng buộc ngành) đã làm, và P10 làm một phần; kết quả chi tiết ở Chương 14. Chưa làm: P4, P5, P6, P8, P9. Phần mô tả ban đầu của từng dự án được giữ nguyên để bạn thấy kế hoạch trước khi biết kết quả.

Mười dự án dưới đây nối tiếp StockAssistant, xếp gần đúng theo thứ tự nên làm. Mỗi dự án đủ lớn để học được một kỹ năng mới, đủ nhỏ để làm xong trong vài tuần, và đều có thể kể trong buổi phỏng vấn. Quy tắc chung: **viết tiêu chí thành công trước khi bắt đầu**, làm trên một nhánh git riêng, và không đổi cấu hình tiền ảo đang chạy.

Độ khó: ★ dễ · ★★ vừa · ★★★ khó.

## P1. Dòng tiền khối ngoại và tự doanh ★★

:::du-an Trạng thái: đã làm, không đạt
Nguồn là VCI IQ. Khối ngoại mua ròng ngược chiều trong mẫu rồi biến mất ngoài mẫu; áp lực lệnh đặt ổn định nhưng đổi nhanh. Thêm 11 yếu tố vào mô hình làm RankIC tăng ở 9/10 nhóm seed nhưng lợi nhuận giảm ở 7/10. Tự doanh bị bỏ vì nguồn công khai chỉ có khoảng một năm lịch sử. Xem mục 14.4.
:::

- **Mục tiêu:** kiểm tra xem mua/bán ròng của khối ngoại và tự doanh công ty chứng khoán có dự báo được lợi nhuận tương đối không.
- **Dữ liệu:** giá trị mua ròng theo ngày của từng mã. Tìm endpoint ở KBS/VCI bằng cách làm giống `src/data/sources/`.
- **Cách làm:**
  1. Viết nguồn dữ liệu mới, có kiểm tra an toàn như nguồn giá.
  2. Tạo yếu tố: mua ròng 5 và 20 phiên chia cho giá trị giao dịch TB; số phiên mua ròng liên tiếp.
  3. Chạy R1 **chỉ trong mẫu**, rồi mới nhìn ngoài mẫu.
  4. Thêm vào mô hình, so RankIC walk-forward có và không có yếu tố mới.
- **Tiêu chí (viết trước):** t ≥ 2 trong mẫu theo chiều kỳ vọng; RankIC của mô hình tăng ít nhất 0,005 ở đa số fold.
- **Bẫy:** dữ liệu khối ngoại công bố cuối ngày, có thể sau 15:00. Kiểm tra giờ công bố để tránh nhìn trước tương lai.

## P2. Yếu tố cơ bản và vốn hoá theo thời gian ★★★

:::du-an Trạng thái: đã làm, không đạt
Báo cáo quý có ngày công bố (VCI IQ), độ trễ trung vị 30 ngày. `ep` là yếu tố đơn lẻ mạnh nhất (t = 4,1) nhưng đưa vào mô hình làm RankIC thấp hơn ở 10/10 nhóm seed. P2b (thứ hạng trong ngày, kết hợp tuyến tính) cũng không đạt. Xem mục 14.5.
:::

- **Mục tiêu:** thêm yếu tố giá trị (P/E, P/B), chất lượng (ROE, biên lợi nhuận), quy mô; có tỷ trọng vốn hoá để bám VN30 đúng cách.
- **Dữ liệu:** báo cáo tài chính quý **kèm ngày công bố**, số cổ phiếu lưu hành theo thời gian.
- **Cách làm:** ghép bằng `pd.merge_asof` theo **ngày công bố** (không phải ngày kết thúc quý), thêm độ trễ an toàn vài ngày; kiểm tra cắt dữ liệu cho mọi yếu tố mới.
- **Tiêu chí:** yếu tố mới đạt tiêu chí R1; danh mục có thêm phiên bản tỷ trọng vốn hoá giảm thua VN30 ở 2024–2025.
- **Kỹ năng:** dữ liệu đúng thời điểm, nối bảng theo thời gian. Đây là kỹ năng được hỏi rất nhiều trong phỏng vấn.

## P3. Đưa mã đã huỷ niêm yết vào dữ liệu ★★

:::du-an Trạng thái: đã làm
219 mã từng ở HOSE được suy ra từ biên độ giá và bước giá (sai số 2–3% số quý). `model_10` gần như không bị ảnh hưởng; sai lệch có thật ở cấp tập mã. Xem mục 14.3.
:::

- **Mục tiêu:** đo **độ lớn** của sai lệch sống sót trong mọi kết quả hiện có.
- **Dữ liệu:** 237 mã huỷ niêm yết VCI còn lịch sử giá.
- **Cách làm:** suy ra sàn cũ (ví dụ từ biên độ dao động ngày lớn nhất: ±7% gợi ý HOSE); chạy lại R1–R3 với tập mã đầy đủ.
- **Tiêu chí:** báo cáo được chênh lệch lợi nhuận của danh mục ngẫu nhiên và `model_10` trước/sau khi thêm mã.

## P4. Đo trượt giá lô lẻ thật ★

- **Mục tiêu:** trả lời câu hỏi quyết định của vốn nhỏ: trượt giá lô lẻ thật là bao nhiêu?
- **Cách làm:** với mỗi lệnh lô lẻ thật (rất nhỏ), ghi giá khớp, giờ khớp vào bảng `holdings`; so với giá mở cửa mà mô phỏng giả định. Có thể ghi thêm giá chào mua/bán của bảng lô lẻ nếu lấy được.
- **Tiêu chí:** sau 20–30 lệnh, ước lượng trượt giá trung bình kèm khoảng tin cậy; so với ngưỡng 0,2%.

## P5. LLM làm bộ lọc rủi ro tin tức ★★

- **Mục tiêu:** dùng mô hình ngôn ngữ đọc tin và công bố thông tin của các mã trong top 5, cảnh báo rủi ro (bị điều tra, phát hành thêm, kiểm toán ngoại trừ, lãnh đạo bán cổ phiếu).
- **Nguyên tắc:** LLM **lọc rủi ro và giải thích**, không ra quyết định mua.
- **Bẫy lớn:** backtest với LLM gần như không thể sạch, vì mô hình đã "đọc" tin tức của quá khứ trong lúc được huấn luyện. Chỉ đánh giá trên giai đoạn **sau** ngày bắt đầu dự án.
- **Tiêu chí:** sau 3 tháng, các mã bị gắn cờ có lợi nhuận tương đối thấp hơn mã không bị gắn cờ; thời gian và chi phí gọi API mỗi ngày ở mức chấp nhận được.

## P6. Mở rộng sang HNX và UPCoM ★★

- **Mục tiêu:** tăng độ rộng (BR trong định luật cơ bản) bằng thêm vài trăm mã.
- **Việc phải đổi:** biên độ (±10% HNX, ±15% UPCoM) nên `LIMIT_HIT` phải theo sàn; ngưỡng thanh khoản; kiểm tra trạng thái riêng của từng sàn.
- **Tiêu chí:** RankIC trên sàn mới dương trong mẫu; danh mục gộp có Sharpe ngoài mẫu không thấp hơn danh mục chỉ HOSE.

## P7. Danh mục có ràng buộc và mô hình rủi ro ★★★

:::du-an Trạng thái: làm một phần, không đạt
Chỉ làm ràng buộc ngành: giới hạn 1 mã mỗi ngành cải thiện mọi chỉ số nhưng trượt tiêu chí Sharpe đã đặt trước. Chưa làm tối ưu rủi ro và hiệp phương sai co rút. Xem mục 14.6.
:::

- **Mục tiêu:** thay chia đều bằng tỷ trọng có kiểm soát rủi ro: giới hạn ngành, tỷ trọng nghịch đảo độ biến động, ma trận hiệp phương sai co rút (shrinkage).
- **Tiêu chí:** cùng tín hiệu, MaxDD hoặc độ biến động giảm mà lợi nhuận ngoài mẫu không giảm quá 10%.
- **Kỹ năng:** tối ưu danh mục, ước lượng hiệp phương sai, đo beta với VN30.

## P8. So sánh với Qlib ★★

- **Mục tiêu:** chuyển dữ liệu sang định dạng của Qlib, chạy mô hình chuẩn LightGBM với bộ đặc trưng Alpha158, so RankIC với `model_10` trên cùng giai đoạn.
- **Giá trị:** học công cụ ngành dùng; kiểm tra độc lập rằng kết quả của dự án không phải do lỗi riêng.

## P9. Chiến lược mua ở phiên ATC ★★★

- **Mục tiêu:** kiểm tra đề xuất bị hoãn từ Giai đoạn 2.5: nếu phát hiện đột biến **trước** phiên ATC (khoảng 14:15) và mua ở giá đóng cửa, có bắt được phần lợi thế mà mua ở giá mở cửa hôm sau đã mất không?
- **Dữ liệu:** giá và khối lượng trong phiên đến khoảng 14:15.
- **Bẫy:** đặc trưng "cả ngày" không dùng được; phải tính lại mọi thứ trên dữ liệu đến 14:15.

## P10. Báo cáo nghiên cứu tự động hằng tuần ★

:::du-an Trạng thái: làm một phần
Báo cáo tuần dạng văn bản (`src/paper/weekly.py`) tự gửi khi tuần khép lại, có RankIC thực tế, độ lệch dữ liệu (PSI) và sức khoẻ pipeline. Chưa dựng thành PDF hay trang dashboard. Xem mục 15.7.
:::

- **Mục tiêu:** mỗi thứ Sáu tự tạo một báo cáo: RankIC thực tế theo tuần, tiền ảo so với mô phỏng cùng kỳ, IC của từng yếu tố trong 3 tháng gần nhất, sức khoẻ pipeline.
- **Cách làm:** tái dùng `docs/handbook/build.py` (Markdown → PDF) hoặc dashboard; gửi tóm tắt qua Telegram.
- **Giá trị:** biến việc theo dõi thành thói quen tự động. Đây là kỹ năng vận hành mà người tuyển dụng đánh giá cao.

:::bai-hoc
Một dự án mở rộng tốt có **câu hỏi rõ, tiêu chí viết trước và kết quả nào cũng có giá trị**. "Khối ngoại không dự báo được gì trên HOSE sau phí" là một kết quả tốt nếu nó được đo đúng cách, và là một câu chuyện phỏng vấn hay không kém một chiến lược thắng.
:::
