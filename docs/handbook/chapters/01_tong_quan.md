# Chương 1. Trader định lượng làm gì?

Chương này trả lời ba câu hỏi: giao dịch định lượng khác gì giao dịch theo cảm nhận, một chiến lược đi qua những bước nào trước khi được dùng tiền thật, và StockAssistant đang đứng ở đâu trên con đường đó.

## 1.1 Hai cách ra quyết định

Một trader truyền thống nhìn biểu đồ, đọc tin, nghe thị trường rồi quyết định. Một trader định lượng cũng có thể bắt đầu từ cùng một ý tưởng, nhưng biến nó thành **một quy tắc đo được**, rồi kiểm tra quy tắc đó trên dữ liệu trước khi bỏ tiền.

| Câu hỏi | Trader theo cảm nhận | Trader định lượng |
|---|---|---|
| Ý tưởng từ đâu? | Kinh nghiệm, tin tức, trực giác | Cũng vậy, nhưng phải viết thành quy tắc cụ thể |
| Làm sao biết ý tưởng đúng? | Thấy vài ví dụ thắng | Đo trên hàng nghìn ngày và hàng trăm mã, có phí, so với mốc |
| Khi thua lỗ? | Dễ giải thích lại cho hợp lý | So với phân phối kỳ vọng; vượt ngưỡng thì dừng |
| Quy mô | Theo dõi được vài chục mã | Quét toàn bộ 400 mã HOSE mỗi ngày |
| Điểm yếu lớn nhất | Cảm xúc, thiên kiến xác nhận | Tự lừa mình bằng backtest (overfitting), mô hình lỗi thời khi thị trường đổi |

Giao dịch định lượng **không** phải là "dùng AI đoán giá". Nó là **phương pháp khoa học áp vào đầu tư**: đặt giả thuyết, đo lường, cố gắng bác bỏ giả thuyết, và chỉ giữ lại thứ sống sót. Phần lớn công sức của một trader định lượng giỏi dành cho việc **chứng minh mình sai** trước khi thị trường làm điều đó với giá đắt hơn.

:::bai-hoc
Lợi thế của trader định lượng không nằm ở mô hình phức tạp mà ở **kỷ luật đo lường**. Trong StockAssistant, phần lớn kết luận quan trọng nhất là những kết luận phủ định ("mua mã đột biến thì lỗ", "mô hình logistic không thắng mua giữ"). Chúng tiết kiệm tiền thật nhiều hơn bất kỳ mô hình nào.
:::

## 1.2 Các vai trò trong ngành

Trong một quỹ hay công ty chứng khoán, công việc định lượng thường chia thành vài vai trò. Ở dự án cá nhân, bạn kiêm hết.

| Vai trò | Công việc chính | Kỹ năng cốt lõi | Phần tương ứng trong dự án |
|---|---|---|---|
| Quant researcher | Tìm và kiểm chứng tín hiệu | Thống kê, machine learning, hiểu thị trường | `src/research/`, `docs/RESEARCH_PLAN.md` |
| Quant developer | Xây hạ tầng nghiên cứu và giao dịch | Python, dữ liệu, kiểm thử, hiệu năng | `src/data/`, `src/paper/`, `daily_run.py` |
| Data engineer | Thu thập, làm sạch, lưu trữ dữ liệu | API, chất lượng dữ liệu, lưu trữ | `src/data/sources/`, `src/data/quality.py` |
| Risk manager | Đo và giới hạn rủi ro | Thống kê rủi ro, kịch bản xấu | Lớp rủi ro VN30 > MA200, tiêu chí MaxDD |
| Quant trader / PM | Vận hành chiến lược, quyết định vốn | Ra quyết định có kỷ luật, giám sát | Tiền ảo, tiêu chí chuyển sang tiền thật |

Ở Việt Nam, các vị trí này có ở khối tự doanh và phân tích của công ty chứng khoán, công ty quản lý quỹ, công ty fintech, và ở các quỹ hoặc công ty giao dịch nước ngoài tuyển làm việc từ xa. Chương 13 bàn kỹ về cách chuẩn bị cho từng vai trò.

## 1.3 Vòng đời một chiến lược

{{fig:lifecycle|<b>Hình 1.1.</b> Vòng đời một chiến lược. Mỗi bước là một "cửa": ý tưởng không qua được thì dừng ở đó, không đi tiếp.}}

Mỗi bước có một câu hỏi riêng và một tiêu chí loại bỏ:

1. **Giả thuyết.** Viết ra *trước khi* nhìn dữ liệu: "mã có dòng tiền đột biến sẽ tăng tiếp trong 5 phiên". Giả thuyết phải đo được và có điều kiện bác bỏ.
2. **Dữ liệu.** Có dữ liệu đủ dài, đủ sạch, và đúng thời điểm không? Dữ liệu tại ngày t chỉ được chứa thông tin đã biết vào ngày t.
3. **Nghiên cứu.** Đo tín hiệu thô, chưa cần giao dịch: tương quan với lợi nhuận tương lai, chia nhóm, theo từng năm.
4. **Backtest.** Mô phỏng giao dịch như thật: giá khớp, phí, thuế, T+2, trần/sàn, lô. Chỉ tin giai đoạn ngoài mẫu.
5. **Kiểm tra độ bền.** Đổi seed, đổi phí, đổi trượt giá, bỏ vài lệnh tốt nhất, xem từng năm. Kết quả phải còn đứng.
6. **Tiền ảo.** Chạy hằng ngày trên dữ liệu mới mà mô hình chưa từng thấy, ít nhất 3 tháng.
7. **Tiền thật nhỏ.** Đo những thứ không mô phỏng được: giá khớp thật, trượt giá lô lẻ, tâm lý của chính bạn.
8. **Mở rộng.** Tăng vốn hoặc thêm thị trường chỉ khi các bước trước vẫn đạt.

Hầu hết ý tưởng chết ở bước 3–5, và đó là điều tốt: **giết ý tưởng sớm thì rẻ, giết muộn thì đắt.** Hành trình của StockAssistant là một ví dụ đầy đủ:

- Ý tưởng "mua mã đột biến" chết ở bước 4 (Giai đoạn 2.5).
- Mô hình phân loại chọn 1 mã chết ở bước 5: đổi seed là kết quả đảo chiều (Giai đoạn 3).
- Mô hình chọn thời điểm thị trường chết ở bước 4 (hướng A).
- Mô hình xếp hạng `model_10` qua được bước 3–5 với điều kiện, và đang ở bước 6.

## 1.4 StockAssistant trong một trang

{{fig:pipeline|<b>Hình 1.2.</b> Luồng xử lý chạy tự động lúc 15:30 mỗi ngày giao dịch (`daily_run.py`).}}

| Giai đoạn | Câu hỏi | Kết luận |
|---|---|---|
| 1. Dữ liệu | Có lấy được dữ liệu sạch, ổn định không? | KBS là nguồn chính, VCI dự phòng; hai nguồn lệch giá đóng cửa ≤ 0,031% |
| 2. Đặc trưng và baseline | Mốc so sánh là gì? | VN-Index mua giữ 2018-01 → 2026-10: +70,6%, MaxDD 45%. Giao cắt MA20/MA50 chỉ giảm sụt giảm, thua về lợi nhuận ở 4/5 mã |
| 2.5. Bộ lọc đột biến | Mua mã đột biến dòng tiền ở phiên sau có lãi không? | Không. Bốn quy tắc lỗ từ −63% đến −86%; lợi thế nằm hết trong cú nhảy giá qua đêm |
| 3. Mô hình phân loại | LightGBM chọn 1 mã mỗi ngày có thắng không? | AUC chỉ 0,49–0,55; cùng một thí nghiệm, đổi seed thì kết quả từ +86% xuống −87% |
| Hướng A | Chọn thời điểm vào/ra thị trường bằng mô hình? | Logistic thua mua giữ ở 6/6 biến thể; quy tắc đơn giản (MA200, độ rộng) giảm sụt giảm khoảng một nửa |
| R1–R4 | Yếu tố, mô hình xếp hạng, danh mục nhiều mã, lớp rủi ro | `model_10` có RankIC ngoài mẫu khoảng 0,04, dương mọi năm. Với vốn 10 triệu, lô chẵn: thắng VN30 ở 12/12 cấu hình, nhưng chỉ 3/6 năm; Deflated Sharpe thấp |
| 4–5. Vận hành, tiền ảo | Kết quả có giữ được trên dữ liệu mới không? | Đang chạy từ 02/11/2026, đánh giá sau tối thiểu 3 tháng |

:::du-an
- Kế hoạch tổng và nhật ký quyết định: `docs/PLAN.md` (mục 8 ghi lý do của từng quyết định lớn).
- Kế hoạch và kết quả nghiên cứu: `docs/RESEARCH_PLAN.md`.
- Pipeline hằng ngày: `daily_run.py`; tiền ảo: `src/paper/`; dashboard: `dashboard/app.py`.
:::

## 1.5 Năm nguyên tắc xuyên suốt

Mọi quyết định thiết kế trong dự án đều quy về năm nguyên tắc. Các chương sau sẽ quay lại chúng nhiều lần.

1. **Giao dịch như thật.** Tín hiệu tính sau khi phiên t đóng cửa thì chỉ khớp được ở giá mở cửa phiên t+1. Phải trừ phí, thuế, chờ T+2, không mua được mã trần cả phiên, không bán được mã sàn cả phiên.
2. **Chỉ tin kết quả ngoài mẫu.** Dữ liệu dùng để chọn tham số (trong mẫu) không được dùng để đánh giá. Trong dự án: trong mẫu 2018-03 → 2021-03, ngoài mẫu 2021-03 → 2026-11.
3. **Đếm số lần thử.** Thử 300 cấu hình thì cấu hình tốt nhất gần như chắc chắn đẹp hơn sự thật. Phải điều chỉnh bằng Deflated Sharpe (Chương 3).
4. **Luôn có mốc so sánh.** Mua giữ VN30/ETF, và danh mục **chọn ngẫu nhiên** có cùng số mã, cùng tần suất đổi. Thắng ngẫu nhiên là điều kiện cần, chưa đủ.
5. **Báo cáo mọi biến thể, ghi nhật ký quyết định.** Không chỉ khoe cấu hình đẹp nhất. Viết lý do trước khi biết kết quả.

:::bai-hoc
Nguyên tắc ngầm thứ sáu: **đơn giản trước, phức tạp sau.** Mô hình phải thắng một quy tắc đơn giản thì mới đáng dùng. Trong dự án, quy tắc "VN30 trên MA200" (một dòng code) bền hơn mô hình logistic với 16 đặc trưng.
:::

:::phong-van
"Vì sao bạn tin chiến lược của mình có lợi thế thật?" là câu hỏi gần như chắc chắn gặp. Câu trả lời tốt không phải "vì backtest lãi 147%", mà là: lợi thế đo bằng gì (RankIC ngoài mẫu), ổn định ra sao (dương mọi năm), đã điều chỉnh cho số lần thử chưa (Deflated Sharpe), và còn đứng không khi tăng chi phí (trượt giá 0,5%). Hãy trả lời được cả những điểm **yếu** của chính chiến lược.
:::

## 1.6 Bài tập chương 1

:::bai-tap
**Bài 1.1.** Viết 3 giả thuyết đầu tư theo mẫu: *"Nếu [điều kiện đo được], thì [kết quả đo được] trong [khoảng thời gian], vì [cơ chế]. Đo bằng [chỉ số]. Bác bỏ nếu [ngưỡng]."* Ví dụ cơ chế: nhà đầu tư phản ứng chậm với tin tốt, quỹ ETF phải mua theo chỉ số.

**Bài 1.2.** Đọc mục 8 "Nhật ký quyết định" trong `docs/PLAN.md`. Chọn 3 quyết định và trả lời: nếu làm ngược lại thì điều gì sẽ sai, và sai bao nhiêu?

**Bài 1.3.** Không nhìn Hình 1.2, đọc `daily_run.py` và vẽ lại các bước của pipeline theo đúng thứ tự, ghi rõ bước nào có thể làm cả lần chạy dừng lại.
:::
