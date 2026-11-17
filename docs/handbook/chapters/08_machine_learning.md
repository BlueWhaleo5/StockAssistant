# Chương 8. Machine learning cho dự báo lợi nhuận

Machine learning trong tài chính khác hẳn nhận dạng ảnh hay dịch máy. Tín hiệu cực yếu, nhiễu cực lớn, và dữ liệu thay đổi tính chất theo thời gian. Chương này giải thích vì sao mô hình của dự án được thiết kế "nhút nhát", cách đọc kết quả của nó, và vì sao mô hình chọn thời điểm thị trường thất bại.

## 8.1 Tín hiệu yếu là bình thường

Nếu một quy luật giá dễ thấy, nhiều người sẽ khai thác nó cho đến khi nó biến mất. Phần còn lại là những quy luật yếu, tốn kém, hoặc có rủi ro mà người khác không muốn gánh. Vì vậy:

- RankIC **0,04–0,05** đã được coi là tốt. Đó là mức của các mô hình chuẩn trong Qlib trên thị trường Trung Quốc.
- IC 0,04 nghĩa là thứ hạng dự báo chỉ giải thích khoảng 0,04² ≈ **0,16%** biến thiên của thứ hạng lợi nhuận. Ngày nào cũng gần như ngẫu nhiên, nhưng cộng dồn hàng nghìn quyết định trên hàng trăm mã thì thành lợi thế (Chương 9).
- AUC của mô hình phân loại ở Giai đoạn 3 chỉ 0,49–0,55. Một AUC 0,75 trong tài chính là dấu hiệu rò rỉ, không phải thành công.

## 8.2 Gradient boosting và LightGBM

**Ý tưởng:** xây một chuỗi cây quyết định nông. Cây sau học phần sai của các cây trước, mỗi cây chỉ đóng góp một phần nhỏ (tốc độ học). Mô hình cuối là tổng của các cây. LightGBM là một cài đặt nhanh, xử lý được giá trị thiếu, rất mạnh với dữ liệu dạng bảng.

Tham số của dự án (`PARAMS` trong `src/research/model.py`) và lý do:

| Tham số | Giá trị | Lý do |
|---|---|---|
| `objective` | `regression` trên nhãn xếp hạng | Dự báo thứ hạng phần trăm trong ngày (Chương 6) |
| `learning_rate` | 0,03 | Học chậm để dừng sớm chính xác hơn |
| `num_leaves` | 31 | Cây vừa phải |
| `min_child_samples` | **500** | Mỗi lá phải có ít nhất 500 dòng: chống học thuộc nhiễu. Với dữ liệu nhiễu, đây là tham số điều chuẩn quan trọng nhất |
| `subsample`, `subsample_freq` | 0,8, 1 | Mỗi cây chỉ thấy 80% số dòng (bagging) |
| `colsample_bytree` | 0,8 | Mỗi cây chỉ thấy 80% số đặc trưng |
| `reg_lambda` | 1,0 | Phạt trọng số lá lớn |
| `n_estimators` + dừng sớm | 1.000, dừng sau 50 vòng không cải thiện | Dừng dựa trên 20% cuối tập train, theo thời gian |

Một con số nói lên tất cả: sau dừng sớm, mô hình chỉ giữ **1–46 cây** (trung vị khoảng 15–18 cây trong Bài 8.3). Mô hình đang nói rằng: "tín hiệu yếu đến mức thêm cây chỉ học thêm nhiễu".

:::loi API của LightGBM thay đổi
Phiên bản LightGBM mới báo tham số `eval_set` của `fit()` sắp bị bỏ. Dự án chuyển sang `eval_X=(X_valid,)` và `eval_y=(y_valid,)`. Bài học: **đọc cảnh báo deprecation ngay khi thấy**, ghi lại phiên bản đang chạy ổn (`requirements.lock`), và có test chạy qua đoạn train để biết ngay khi thư viện đổi hành vi.
:::

## 8.3 Từ phân loại sang xếp hạng

| | Giai đoạn 3: phân loại | R2: xếp hạng (`model_10`) |
|---|---|---|
| Nhãn | Tăng > 2% sau h phiên | Thứ hạng phần trăm lợi nhuận 10 phiên trong ngày |
| Đầu vào | 22 đặc trưng | 22 đặc trưng + 17 yếu tố = 39 |
| Cách dùng | Mua 1 mã xác suất cao nhất | Danh mục top k, đổi ít |
| Chất lượng ngoài mẫu | AUC 0,49–0,55 | RankIC 0,040–0,044, t 2,7–4,3, dương 61–62% số ngày |
| Độ bền | Đổi seed: +86% → −87% | Trung bình 3 seed; dương ở mọi năm |

Kết quả R2 đầy đủ, ngoài mẫu:

| Mô hình | Giữ | RankIC | t | Nhóm tốt nhất sau phí, mỗi năm |
|---|---|---|---|---|
| `model_10` | 5 / 10 / 20 phiên | 0,040 / 0,044 / 0,044 | 4,3 / 3,6 / 2,7 | +3,3% / +5,3% / +3,4% |
| `model_20` | 5 / 10 / 20 phiên | 0,025 / 0,033 / 0,039 | 3,2 / 3,0 / 2,3 | +2,7% / +4,8% / +2,8% |

## 8.4 Đọc kết quả của mô hình

{{fig:ic_by_year|<b>Hình 8.1.</b> RankIC của `model_10` dương ở cả 6 năm ngoài mẫu, nhưng dao động lớn: 2024 gần như bằng 0. Một năm IC thấp không có nghĩa là mô hình hỏng, nhưng ba năm liền thì cần xem lại.}}

{{fig:quintiles|<b>Hình 8.2.</b> Năm nhóm điểm tăng đều (đơn điệu), và nhóm 5 tốt nhất, khác với `low_vol` ở Chương 5. Đây là hình dạng một danh mục chỉ mua cần.}}

So với các yếu tố đơn, cùng giai đoạn ngoài mẫu, giữ 10 phiên (Bài 8.2):

| Tín hiệu | RankIC | t (không chồng lấn) | Ngày IC > 0 |
|---|---|---|---|
| `model_10` | +0,044 | +3,5 | 61% |
| `low_vol` | +0,044 | +2,5 | 56% |
| `mom_12_1` | +0,005 | +0,2 | 53% |
| `low_price` | +0,002 | +0,3 | 48% |
| `rev_1w` | −0,000 | +0,4 | 50% |

Hai điều đáng chú ý:
- IC trung bình của mô hình **ngang** `low_vol`, nhưng **ổn định hơn** (t 3,5 so với 2,5; 61% so với 56% số ngày dương).
- Quan trọng hơn, mô hình được train walk-forward, **chỉ trên quá khứ**, nên không có lợi thế nhìn lại. Còn `low_vol` chỉ "tốt" khi ta đã biết kết quả ngoài mẫu (Chương 5).

`low_price` và `mom_12_1` đứng riêng thì gần như vô dụng, nhưng lại nằm trong nhóm đặc trưng quan trọng nhất của mô hình. Mô hình khai thác chúng qua **tương tác** với các đặc trưng khác, điều mà trung bình đơn giản không làm được.

## 8.5 Mức quan trọng của đặc trưng và cái bẫy diễn giải

Đặc trưng quan trọng nhất của `model_10` theo mức đóng góp (gain): `index_close_ma50` (0,082), `breadth_ma20` (0,081), `low_price` (0,081), rồi `low_vol`, `mom_12_1`, `mom_3`.

Điều lạ: hai đặc trưng đứng đầu là đặc trưng **toàn thị trường**, có **cùng một giá trị cho mọi mã trong ngày**. Với nhãn xếp hạng trong ngày, một đặc trưng như vậy **một mình không thể xếp hạng** được gì. Giá trị của nó chỉ có thể đến từ **tương tác**: "khi thị trường yếu, mã biến động thấp tốt hơn; khi thị trường mạnh, mã quán tính tốt hơn".

Kiểm tra bằng cách bỏ đặc trưng rồi train lại (ablation), trên 11 fold (Bài 8.3):

| | Đủ 39 đầu vào | Bỏ 2 đặc trưng thị trường |
|---|---|---|
| RankIC trung bình 11 fold | 0,0422 | 0,0385 |
| Fold 3 (test 2022-03) | 0,089 | 0,051 |
| Fold 7 (test 2024-03) | −0,007 | 0,024 |

Đặc trưng thị trường giúp **một chút** về trung bình, nhưng không ổn định giữa các fold. Mức quan trọng 0,08 không có nghĩa là "8% lợi thế đến từ đây".

:::bai-hoc
1. **Mức quan trọng không phải là quan hệ nhân quả**, cũng không phải phần đóng góp vào lợi nhuận. Nó chỉ cho biết mô hình hay chia nhánh theo đặc trưng đó.
2. Muốn biết một đặc trưng có giá trị không, **bỏ nó ra và train lại**, rồi so trên nhiều fold.
3. Với nhãn xếp hạng, đặc trưng toàn thị trường chỉ có ích qua tương tác. Nếu thấy nó đứng đầu, hãy hỏi mô hình đang tương tác nó với cái gì.
:::

## 8.6 Vì sao mô hình chọn thời điểm thị trường thất bại

Hướng A hỏi: "nên có tiền trong thị trường hay đứng ngoài?". Mô hình logistic dùng 16 đặc trưng toàn thị trường, phương tiện là ETF VN30. Kết quả ngoài mẫu, đo trên VN30:

| Chiến lược | Tổng | MaxDD | Sharpe | Thời gian có tiền trong thị trường |
|---|---|---|---|---|
| Mua giữ | +50,7% | 42,5% | 0,46 | 100% |
| Giá > MA200 | +38,3% | 24,8% | 0,46 | 68% |
| MA20 > MA50 | +30,2% | 30,9% | 0,40 | 58% |
| Độ rộng thị trường > 50% | +23,2% | **15,6%** | 0,40 | 46% |
| Logistic (6 biến thể) | từ −18,5% đến +22,0% | 29–42% | | 73–94% |

Logistic thua mua giữ ở **cả 6 biến thể**, phần lớn thua cả quy tắc đơn giản. Lý do sâu xa: chọn thời điểm có **rất ít quyết định độc lập**. Trong 8 năm, thị trường chỉ đổi chế độ vài chục lần, nên mô hình gần như không có mẫu để học. Ngược lại, xếp hạng mã có hàng trăm quyết định mỗi ngày.

Quy tắc đơn giản không thắng về lợi nhuận, nhưng **giảm sụt giảm khoảng một nửa**. Vì vậy chúng được giữ lại làm **lớp rủi ro** cho danh mục (Chương 9), chứ không làm tín hiệu sinh lời.

:::bai-hoc
Khi số quyết định độc lập ít, mô hình phức tạp gần như chắc chắn overfit. Hãy đếm số "lần đặt cược độc lập" trước khi chọn độ phức tạp của mô hình.
:::

## 8.7 Train lại định kỳ và giám sát

- **Train lại mỗi 20 phiên** (`paper.retrain_sessions`) trên 3 năm gần nhất có nhãn, có khoảng đệm và dừng sớm giống hệt một fold walk-forward (`train_latest` trong `src/research/model.py`).
- **Phiên bản mô hình** đặt theo ngày train (`rank_2026-11-02`), lưu cùng dự đoán trong bảng `predictions`, để biết dự đoán nào đến từ mô hình nào.
- **RankIC thực tế**: mỗi ngày lưu điểm của mọi mã; khi đủ 10 phiên thì điền lợi nhuận thật và tính RankIC (`live_ic` trong `src/paper/live.py`). Đây là chỉ số sớm nhất cho biết mô hình còn sống hay không, sớm hơn nhiều so với lợi nhuận danh mục.

Dấu hiệu cần xem lại mô hình: RankIC thực tế âm kéo dài nhiều tuần; phân phối đặc trưng đổi hẳn so với lúc train (ví dụ thanh khoản toàn thị trường tăng gấp đôi); số mã đủ điều kiện thay đổi mạnh.

## 8.8 Còn deep learning thì sao?

Chưa cần, vì ba lý do:
1. Gu, Kelly và Xiu (2020) cho thấy với dữ liệu dạng bảng, mạng nơ-ron chỉ hơn cây quyết định một chút, và các tín hiệu quan trọng nhất vẫn là quán tính, thanh khoản, biến động.
2. Dữ liệu dự án có khoảng 430 nghìn dòng nhưng tỷ lệ tín hiệu trên nhiễu cực thấp. Mô hình càng linh hoạt càng dễ học nhiễu.
3. Ngân sách phức tạp nên dành cho **dữ liệu mới** (khối ngoại, cơ bản) trước, vì đó là nơi có thông tin chưa được khai thác. Chương 14 cho thấy điều kiện đi kèm: thêm dữ liệu mới vào mô hình chưa chắc giúp ích, và cách đưa vào quan trọng ngang với bản thân dữ liệu.

:::phong-van
"Giải thích gradient boosting cho người không chuyên trong ba câu."
1. Mô hình là tổng của nhiều cây quyết định nhỏ, mỗi cây là một chuỗi câu hỏi có/không về dữ liệu.
2. Mỗi cây mới được xây để sửa phần sai của các cây trước, và chỉ được đóng góp một phần nhỏ.
3. Dừng thêm cây khi kết quả trên dữ liệu chưa thấy không còn cải thiện, để không học thuộc nhiễu.

Câu hỏi nối tiếp thường gặp: "Tham số nào bạn chỉnh đầu tiên khi dữ liệu nhiễu?" Trả lời: số mẫu tối thiểu mỗi lá, tốc độ học kèm dừng sớm, và tỷ lệ lấy mẫu dòng/cột.
:::

## 8.9 Bài tập chương 8

:::bai-tap
**Bài 8.1.** Vì sao `min_child_samples = 500` hợp lý cho dữ liệu này? Dự đoán điều gì xảy ra với RankIC ngoài mẫu nếu giảm xuống 20, rồi kiểm tra bằng Bài 8.3.

**Bài 8.2 [code].** Chạy `bt08_chat_luong_mo_hinh.py`. Năm nào mô hình yếu nhất? Tìm hiểu thị trường năm đó có gì đặc biệt (gợi ý: nhóm mã nào dẫn dắt VN30).

**Bài 8.3 [code].** Chạy `bt08b_train_mot_fold.py`. Thêm một bộ đầu vào chỉ gồm 2 đặc trưng thị trường. RankIC ra sao, và vì sao? Thử thêm `learning_rate = 0.01` và so số cây sau dừng sớm.

**Bài 8.4.** Mô hình dừng sớm ở khoảng 15–18 cây. Điều đó nói gì về độ mạnh của tín hiệu? Nếu một ngày mô hình dừng ở 900 cây, bạn sẽ kiểm tra những gì đầu tiên?

**Bài 8.5.** Viết một đoạn ngắn (5–7 câu) giải thích vì sao mô hình chọn thời điểm thị trường thất bại, cho một người chỉ biết đầu tư cơ bản.
:::
