# Chương 13. Chuẩn bị phỏng vấn

Chương này giúp bạn biến StockAssistant thành lợi thế trong phỏng vấn: kể dự án mạch lạc, trả lời câu hỏi kiến thức bằng ví dụ thật, và vượt qua các vòng xác suất, lập trình, thiết kế hệ thống.

## 13.1 Các vị trí và trọng tâm

| Vị trí | Thường kiểm tra | Ôn ở đâu trong tài liệu |
|---|---|---|
| Quant researcher | Thống kê, ML, thiết kế nghiên cứu, đọc kết quả, tình huống "bạn sẽ kiểm tra thế nào" | Chương 3, 5–9; mục 13.3–13.4 |
| Quant developer | Lập trình, cấu trúc dữ liệu, thiết kế hệ thống, kiểm thử, hiệu năng | Chương 4, 7, 10; mục 13.5–13.6 |
| Quant trader | Xác suất nhanh, tính nhẩm, ra quyết định khi bất định, rủi ro | Chương 2, 3, 9; mục 13.4 |
| Data scientist tại CTCK/fintech | pandas/SQL, thống kê ứng dụng, trình bày cho người không chuyên | Chương 3–5; mục 13.5 |
| Data / ML engineer | Pipeline dữ liệu, SQL, kiểm thử, Docker, điều phối (Airflow), theo dõi thí nghiệm, vận hành an toàn | Chương 4, 10, 15; mục 13.5–13.6 |
| Risk | Sụt giảm, VaR, kịch bản, chi phí, giới hạn | Chương 3, 9 |

## 13.2 Kể về StockAssistant

### Phiên bản 2 phút (theo khung STAR)

> **Bối cảnh.** Tôi xây một hệ thống gợi ý cổ phiếu HOSE cho vốn cá nhân nhỏ, chạy tự động sau mỗi phiên.
>
> **Nhiệm vụ.** Câu hỏi chính không phải "làm sao lãi nhiều nhất", mà là "có lợi thế thật sau phí, trên dữ liệu ngoài mẫu hay không", trước khi bỏ tiền thật.
>
> **Hành động.** Tôi tự viết tầng dữ liệu cho khoảng 400 mã từ 2018, có nguồn dự phòng và kiểm tra chất lượng. Bộ mô phỏng giao dịch như thật: khớp giá mở cửa phiên sau, T+2, trần/sàn, lô chẵn, phí và thuế. Ba hướng đầu thất bại có kiểm soát: mua đuổi đột biến, phân loại tăng/giảm, chọn thời điểm thị trường. Sau đó tôi chuyển sang cách làm của Qlib và Alphalens: đánh giá 17 yếu tố, mô hình LightGBM xếp hạng train walk-forward có khoảng đệm, danh mục top-k có vùng đệm và lớp rủi ro. Tôi đếm khoảng 300 lần thử, điều chỉnh bằng Deflated Sharpe, so với danh mục ngẫu nhiên.
>
> **Kết quả.** Mô hình có RankIC ngoài mẫu 0,044 (t 3,5), dương cả 6 năm. Với vốn 10 triệu, danh mục thắng VN30 ở 12/12 cấu hình, nhưng chỉ thắng 3/6 năm và Deflated Sharpe thấp. Vì vậy tôi **chưa** dùng tiền thật. Hệ thống đang chạy tiền ảo 3 tháng với tiêu chí viết trước, và sổ lệnh ảo khớp bộ mô phỏng nghiên cứu đến sai số 10<sup>−12</sup>.

### Những con số nên thuộc

| Chủ đề | Con số |
|---|---|
| Dữ liệu | 408 cổ phiếu HOSE, từ 2018; tập nghiên cứu 367 mã đủ thanh khoản (≥ 1 tỷ đồng/phiên) |
| Thất bại có ích | Đột biến: −63% đến −86%; lợi thế nằm trong cú nhảy qua đêm 1,1–2,6%. Đổi seed: +86% → −87% |
| Tín hiệu | `model_10`: RankIC 0,044, t 3,5, dương 61% số ngày; 5 nhóm đơn điệu từ −0,38% đến +0,44% mỗi kỳ |
| Danh mục | Vốn 10 triệu: trung vị +147% so với VN30 +51,3%; MaxDD trung vị 21% |
| Khiêm tốn | Thắng chủ yếu nhờ 2021–2022; DSR ≤ 0,46 sau khoảng 300 lần thử; trượt giá 0,5% xoá gần hết lợi thế |
| Kỹ thuật | Walk-forward 12 fold, khoảng đệm 11 phiên; 222 test, `ruff` và `mypy` sạch, CI; pipeline tự động có sao lưu, khoá, cảnh báo; Docker và Airflow đã thử trên bản sao |
| Giai đoạn 2.0 | Bốn hướng mở rộng đều không đạt tiêu chí viết trước. Cùng cấu hình cho +59% đến +187% chỉ vì seed. RankIC tăng không đồng nghĩa lợi nhuận tăng (khối ngoại, chỉ số cơ bản). `ep`: t = 4,1 nhưng làm mô hình tệ hơn |

### Phiên bản 10 phút

Đi theo đúng vòng đời chiến lược (Hình 1.1): giả thuyết → dữ liệu (thiếu phiên, sai lệch sống sót) → nghiên cứu (R1) → mô hình (R2, nhãn xếp hạng) → backtest (luật khớp, walk-forward) → độ bền (seed, trượt giá, từng năm, DSR) → tiền ảo. Dành 1 phút cho **điều bạn sẽ làm khác đi** và 1 phút cho **hạn chế còn tồn tại**.

:::phong-van Câu hỏi nối tiếp hay gặp
- **"Điểm yếu lớn nhất của kết quả?"** Một giai đoạn ngoài mẫu duy nhất; sai lệch sống sót; trượt giá lô lẻ chưa đo thật; xấp xỉ T+2 hơi lạc quan.
- **"Nếu có thêm một tháng?"** Đo trượt giá thật (P4), đưa mã huỷ niêm yết vào dữ liệu (P3), thêm dữ liệu khối ngoại (P1). Hai hướng sau đã làm ở giai đoạn 2.0 (Chương 14) và đều cho kết quả âm, nên câu trả lời hiện nay nên là: đo trượt giá thật, mô hình riêng cho khoảng giữ 20 phiên, và đo đuôi trên của bảng xếp hạng.
- **"Vì sao không dùng deep learning?"** Tín hiệu trên nhiễu quá thấp; với dữ liệu bảng, cây quyết định ngang ngửa; ngân sách phức tạp nên dành cho dữ liệu mới.
- **"Bạn học được gì?"** Chọn một bài học có câu chuyện: kết quả đẹp là triệu chứng lỗi (AUC = 1,000), hoặc đo ở giá khớp được thật (cú nhảy qua đêm).
:::

## 13.3 Câu hỏi kiến thức và gợi ý trả lời

**Thống kê và tài chính**

1. **Sharpe khác Sortino thế nào? Khi nào Sharpe gây hiểu lầm?** Sortino chỉ phạt biến động chiều giảm. Sharpe gây hiểu lầm khi lợi nhuận lệch hoặc đuôi dày (bán quyền chọn: Sharpe cao đến khi sập), khi tài sản kém thanh khoản (giá "mượt" giả tạo), khi lịch sử ngắn, và khi đã thử nhiều cấu hình.
2. **Vì sao độ biến động năm hoá bằng σ<sub>ngày</sub> × √250? Khi nào sai?** Vì giả định các ngày độc lập nên phương sai cộng dồn. Sai khi lợi nhuận tự tương quan (xu hướng, đảo chiều) hoặc biến động theo cụm.
3. **IC, ICIR và IR khác nhau ra sao?** IC là tương quan giữa dự báo và lợi nhuận. ICIR là IC trung bình chia độ lệch chuẩn của IC, đo độ ổn định. IR là lợi nhuận vượt mốc chia độ lệch của phần vượt. Định luật cơ bản: IR ≈ TC × IC × √BR.
4. **Bạn xử lý đa kiểm định thế nào?** Đếm số lần thử; Deflated Sharpe; giữ một giai đoạn kiểm tra chưa chạm; viết tiêu chí trước; ngưỡng t ≥ 3 cho yếu tố mới; kiểm tra trên dữ liệu mới (tiền ảo).
5. **t-stat của IC với nhãn 20 phiên tính thế nào?** Nhãn chồng lấn làm các ngày liền nhau gần như trùng nhau. Lấy mẫu mỗi 20 phiên một lần, hoặc dùng sai số chuẩn Newey–West. Ví dụ thật: `low_vol` t ngây thơ 8,5, t đúng 2,0.
6. **Vì sao MaxDD quan trọng dù đã có độ biến động?** Nó đo đường đi chứ không chỉ độ rộng; quyết định khả năng chịu đựng của nhà đầu tư; liên quan đến thời gian hồi phục.

**Backtest**

7. **Cho ví dụ thiên lệch nhìn trước.** Khớp ở giá đóng cửa của chính ngày tạo tín hiệu; dùng trạng thái niêm yết hôm nay cho quá khứ; báo cáo tài chính gắn theo ngày kết thúc quý; chuẩn hoá bằng thống kê cả giai đoạn; `rolling(center=True)`.
8. **Sai lệch sống sót làm kết quả lệch theo hướng nào?** Thường lạc quan hơn, vì mã yếu bị huỷ niêm yết đã biến mất. Cách sửa: dữ liệu có cả mã đã huỷ niêm yết, tập mã theo thời điểm.
9. **Vì sao không dùng k-fold xáo trộn cho chuỗi thời gian?** Dữ liệu tương lai lọt vào tập train; nhãn chồng lấn làm train và test chia sẻ thông tin. Dùng walk-forward có khoảng đệm (purging/embargo), hoặc CPCV của López de Prado.
10. **Mô hình hoá chi phí giao dịch thế nào?** Phí, thuế, chênh lệch mua bán, tác động giá. Tác động giá thường xấp xỉ theo căn bậc hai: tỷ lệ với σ × √(khối lượng lệnh / khối lượng thị trường). Với lệnh nhỏ, phí và chênh lệch chiếm ưu thế.
11. **Làm sao biết backtest bị overfit?** Kết quả giảm mạnh ngoài mẫu; nhạy với tham số nhỏ; phụ thuộc seed; tập trung vào vài giai đoạn; Deflated Sharpe thấp; xác suất overfit (PBO) cao.
12. **Sức chứa (capacity) của chiến lược là gì?** Số vốn tối đa trước khi chi phí tác động giá ăn hết lợi thế. Phụ thuộc thanh khoản của mã được chọn và vòng quay.

**Machine learning**

13. **Vì sao dùng nhãn xếp hạng trong ngày?** Loại phần chung của thị trường, bền với ngoại lai, khớp với việc chọn top k. Đổi lại phải xử lý rủi ro thị trường bằng lớp riêng.
14. **Điều chuẩn gradient boosting với dữ liệu nhiễu?** Số mẫu tối thiểu mỗi lá lớn, tốc độ học nhỏ kèm dừng sớm trên dữ liệu kiểm định theo thời gian, lấy mẫu dòng/cột, phạt L2, cây nông.
15. **Diễn giải mức quan trọng của đặc trưng thế nào cho đúng?** Đó là tần suất hoặc mức cải thiện khi chia nhánh, không phải quan hệ nhân quả. Dùng thêm SHAP và **ablation**: bỏ đặc trưng, train lại, so nhiều fold.
16. **Theo dõi mô hình suy giảm thế nào?** IC thực tế theo thời gian, phân phối đặc trưng so với lúc train, tỷ lệ dự báo cực đoan, kết quả danh mục so với mô phỏng.
17. **Chọn top 5 trong 360 mã: đo bằng AUC có đủ không?** Không. AUC đo toàn bộ thứ hạng; điều cần là chất lượng đầu bảng: lợi nhuận nhóm 5, độ chính xác ở top k, IC của nhóm đầu.

**Danh mục và rủi ro**

18. **Chia đều, theo vốn hoá hay nghịch đảo độ biến động?** Chia đều đơn giản và tận dụng tín hiệu ở mã nhỏ. Theo vốn hoá bám chỉ số, sức chứa lớn. Nghịch đảo biến động cân bằng rủi ro. Chọn theo mục tiêu và mốc so sánh.
19. **Kiểm soát vòng quay thế nào?** Xét lại thưa hơn, vùng đệm, TopkDropout, ngưỡng lợi ích tối thiểu trước khi đổi, gộp tín hiệu chậm.
20. **Ưu nhược của lớp rủi ro theo xu hướng?** Giảm sụt giảm trong thị trường giảm kéo dài; đổi lại bỏ lỡ nhịp hồi đầu và bị "quất" khi thị trường đi ngang.

**Dữ liệu và hệ thống**

21. **Nối dữ liệu cơ bản vào giá sao cho đúng thời điểm?** `merge_asof` theo **ngày công bố**, hướng về quá khứ, theo từng mã, thêm độ trễ an toàn.
22. **Pipeline hằng ngày cần những tính chất gì?** Chạy lại cho cùng kết quả (idempotent); bỏ qua khi không có phiên mới; ngưỡng lỗi rõ ràng; ghi lại mọi lần chạy; cảnh báo; sao lưu; khoá chạy trùng.
23. **Bảo vệ máy khi tự động tải dữ liệu thế nào?** Danh sách máy chủ cho phép, TLS, không đi theo chuyển hướng, giới hạn kích thước, kiểm tra kiểu và giá trị, không nạp định dạng chạy được mã, bí mật ở một chỗ và không vào log.
24. **RankIC tăng nhưng lợi nhuận giảm. Vì sao?** RankIC đo cả tập mã. Phần tăng có thể nằm ở nhóm đáy (nhận ra mã xấu), vô dụng với danh mục chỉ mua. Phải đo lợi nhuận vượt trội của top k và top 20%. Ví dụ thật: thêm dữ liệu khối ngoại.
25. **Hai cấu hình cho kết quả khác nhau, làm sao biết cái nào hơn?** Kết quả là phân phối qua nhiều lần train. Chạy nhiều nhóm seed, so theo cặp trên cùng mô hình, dùng kiểm định dấu, và nhớ rằng ghép cặp không chữa được thiên lệch do chọn cấu hình sau khi nhìn dữ liệu.
26. **Vì sao yếu tố có t = 4,1 lại làm mô hình tệ hơn?** Hai tín hiệu độc lập lẽ ra gộp lại tốt hơn; vấn đề nằm ở cách mô hình học. Giả thuyết: đặc trưng đổi chậm bị dùng như nhận dạng từng mã. Nêu rõ đó là giả thuyết chưa kiểm tra, và cách chữa đã thử (thứ hạng trong ngày) không giúp.
27. **Airflow hơn Task Scheduler ở đâu, và khi nào không nên chuyển?** Hơn ở thử lại từng bước, quan sát, bỏ qua theo điều kiện. Nhưng thêm nhiều thành phần có thể hỏng cho một pipeline chạy một lần mỗi ngày; không chuyển giữa phép thử đang chạy khi chưa có lợi ích rõ.
28. **Làm sao thay đổi hệ thống đang chạy mà không phá phép thử?** Môi trường riêng, bản sao dữ liệu, gắn chỉ đọc, mặc định tắt, tránh khung giờ chạy, và dấu vân tay SHA-256 của đường chạy thật trước và sau.
29. **Một bước pipeline nên thử lại khi nào?** Khi nó idempotent: chạy lại cùng đầu vào cho cùng trạng thái cuối và không ghi dở. `fetch_prices` (tải tăng dần) thử lại được; `paper_trade` (ghi sổ lệnh) thì không tự thử lại.
30. **CI của dự án này kiểm tra gì và vì sao test phải chạy không cần dữ liệu?** `ruff`, `mypy`, `pytest`, build Docker. Máy CI không có `data/`; test dùng dữ liệu tổng hợp nên chạy được ở mọi nơi, và đó là điều đã được kiểm chứng trên bản sao không có dữ liệu.

## 13.4 Xác suất nhanh

| # | Câu hỏi | Đáp án |
|---|---|---|
| 1 | Thử 20 chiến lược vô dụng độc lập, mỗi cái 5% khả năng "đạt" nhờ may. Xác suất có ít nhất một cái đạt? | 1 − 0,95<sup>20</sup> ≈ **64%** |
| 2 | Tung đồng xu cân đối. Kỳ vọng số lần tung đến khi được 2 mặt ngửa liên tiếp? | **6** |
| 3 | Kỳ vọng của số lớn hơn trong hai số ngẫu nhiên đều trên (0, 1)? | **2/3** |
| 4 | Lệnh thắng 55%, lãi và lỗ bằng nhau 1 đơn vị. Sau 100 lệnh, xác suất tổng vẫn lỗ khoảng bao nhiêu? | Kỳ vọng +10, độ lệch chuẩn ≈ 9,95 → khoảng **16%** |
| 5 | Kelly cho cược tỷ lệ 1:1, xác suất thắng 55%? | f* = 2p − 1 = **10%** vốn |
| 6 | Hai chiến lược độc lập, mỗi cái Sharpe 1, cùng độ biến động. Sharpe của danh mục chia đều? | **√2 ≈ 1,41**. Đa dạng hoá là "bữa trưa miễn phí" duy nhất |

:::phong-van
Ở vòng xác suất, người phỏng vấn đánh giá **cách bạn suy nghĩ** nhiều hơn đáp án. Nói to các bước: đặt biến, viết phương trình, kiểm tra trường hợp biên, ước lượng nhanh để kiểm tra lại. Câu 4 là cách tốt để nói về Chương 7: "đây là lý do một danh mục 70 lệnh không chứng minh được gì".
:::

## 13.5 Lập trình với pandas và SQL

Năm việc pandas thường gặp, kèm lời giải ngắn:

```python
# (a) Thứ hạng phần trăm trong ngày (nhãn xếp hạng)
df["rank"] = df.groupby("date")["fwd_ret_10"].rank(pct=True)

# (b) Trung bình trượt 20 phiên theo từng mã, không lẫn dữ liệu giữa các mã
df = df.sort_values(["symbol", "date"])
df["ma20"] = df.groupby("symbol")["close"].transform(lambda s: s.rolling(20).mean())

# (c) RankIC theo ngày
ic = df.groupby("date").apply(lambda g: g["score"].corr(g["fwd_ret_10"], method="spearman"))

# (d) Nối báo cáo tài chính theo ngày công bố, đúng thời điểm
merged = pd.merge_asof(prices.sort_values("date"), fin.sort_values("published"),
                       left_on="date", right_on="published", by="symbol", direction="backward")

# (e) Max drawdown của một chuỗi giá trị
max_dd = (equity / equity.cummax() - 1).min()
```

Câu hỏi bẫy hay gặp: "Đoạn `df['ma20'] = df['close'].rolling(20).mean()` trên bảng dài nhiều mã sai ở đâu?" Trả lời: cửa sổ trượt chạy qua ranh giới giữa các mã, nên 19 dòng đầu của mỗi mã dùng giá của mã trước. Phải `groupby("symbol")`. Ngoài ra, nếu bảng chưa sắp xếp theo ngày thì kết quả vô nghĩa.

Việc thứ sáu là SQL, thường xuất hiện cùng pandas ở vị trí kỹ sư dữ liệu:

```sql
-- (f) Hạng của điểm dự đoán trong từng ngày, và số mã mỗi ngày (hàm cửa sổ)
SELECT trade_date, symbol,
       RANK() OVER (PARTITION BY trade_date ORDER BY probability DESC) AS rank_in_day,
       COUNT(*) OVER (PARTITION BY trade_date) AS names
FROM predictions;
```

Câu hỏi nối tiếp: "Làm sao tính tương quan hạng trong SQL khi không có hàm tương quan?" Trả lời: tính hạng bằng `RANK()` cộng nửa số giá trị trùng, rồi dùng công thức Pearson trên các hạng (xem `src/storage/sql/live_ic.sql`).

## 13.6 Thiết kế hệ thống

**Đề bài:** "Thiết kế hệ thống cập nhật dữ liệu và tạo tín hiệu hằng ngày cho 400 mã cổ phiếu."

Khung trả lời, có thể minh hoạ bằng chính StockAssistant:

1. **Yêu cầu:** chạy sau 15:00 mỗi ngày giao dịch; xong trước giờ bạn xem tín hiệu; chịu được nguồn lỗi; kiểm tra lại được mọi quyết định.
2. **Thành phần:** tải dữ liệu (retry, nguồn dự phòng, giới hạn tốc độ) → kiểm tra (an toàn, chất lượng) → lưu trữ (file theo mã, cập nhật tăng dần) → đặc trưng → mô hình (đăng ký phiên bản, train lại định kỳ) → tín hiệu và sổ lệnh → báo cáo.
3. **Tính chất:** idempotent; bỏ qua khi không có phiên mới; ngưỡng lỗi (dừng nếu quá 10% số mã lỗi); khoá chạy trùng.
4. **Quan sát được:** bảng lần chạy, log xoay vòng, cảnh báo khi lỗi hoặc im lặng nhiều ngày, dashboard.
5. **Kiểm thử:** test đơn vị, phép thử chống rò rỉ, test tương đương giữa mô phỏng và sổ lệnh, test trường hợp biên.
6. **Mở rộng:** tải song song có giới hạn; tách lưu trữ sang cơ sở dữ liệu cột khi dữ liệu lớn; tách lịch chạy khỏi máy cá nhân.

## 13.7 Câu hỏi hành vi

| Câu hỏi | Câu chuyện từ dự án |
|---|---|
| "Kể về một lần bạn sai." | Giả thuyết đột biến (Giai đoạn 2.5): đặt điểm quyết định trước, dữ liệu bác bỏ, ghi lại và đổi hướng thay vì chỉnh ngưỡng cho đẹp |
| "Một lần bạn tìm ra lỗi nghiêm trọng." | AUC = 1,000: nhận ra kết quả quá tốt, truy ra cột trùng tên, sửa và thêm test để lỗi không lặp lại |
| "Một lần bạn phải nói không với kết quả đẹp." | Không chọn `low_vol` sau khi thấy kết quả ngoài mẫu; không đổi sang R = 5; không dùng tiền thật khi Deflated Sharpe thấp |
| "Bạn làm việc với yêu cầu mơ hồ thế nào?" | Chuyển "muốn hệ thống thông minh theo dõi mã" thành câu hỏi đo được, tiêu chí viết trước và các giai đoạn có điểm quyết định |

## 13.8 Câu hỏi nên hỏi lại nhà tuyển dụng

- Quy trình nghiên cứu của nhóm tránh overfit thế nào? Một chiến lược đi từ ý tưởng đến vốn thật qua những cửa nào?
- Chiến lược bị "khai tử" khi nào và ai quyết định?
- Hạ tầng dữ liệu: dữ liệu đúng thời điểm, mã huỷ niêm yết, dữ liệu trong phiên có sẵn không?
- Sau 6 tháng, người ở vị trí này được coi là thành công nếu làm được gì?

## 13.9 Danh sách kiểm tra trước buổi phỏng vấn

- ☐ Chạy được toàn bộ dự án từ đầu: `python daily_run.py`, `pytest -q`, dashboard.
- ☐ Thuộc bảng con số ở mục 13.2; nói được hạn chế của từng con số.
- ☐ Vẽ được trên bảng: walk-forward có khoảng đệm, luồng pipeline, 5 nhóm của yếu tố.
- ☐ Giải thích được trong 1 phút: RankIC, Deflated Sharpe, nhãn xếp hạng, vùng đệm.
- ☐ Ôn lại Chương 3, 6, 7. Đó là nơi câu hỏi khó nhất thường rơi vào.
- ☐ Chuẩn bị một trang tóm tắt dự án và đường dẫn đến mã nguồn sạch, có README.
- ☐ Giải thích được vì sao RankIC tăng nhưng lợi nhuận có thể giảm (Chương 14) và so sánh hai cấu hình bằng phép so theo cặp.
- ☐ Vẽ được DAG `stock_daily` và nói được vì sao `paper_trade` không tự thử lại (Chương 15).
- ☐ Chạy được `docker compose run --rm status` và giải thích từng lựa chọn bảo mật trong `docker-compose.yml`.
