# Chương 14. Giai đoạn 2.0: mở rộng nghiên cứu và những điều học được

Sau khi `model_10` được chọn và đưa vào tiền ảo, câu hỏi tự nhiên là: **có cải thiện được nó không?** Chương này kể bốn hướng mở rộng đã làm trong tháng 11/2026 (mã đã rời sàn, dòng tiền khối ngoại, chỉ số cơ bản, ràng buộc ngành), kèm một công cụ đo mà cả bốn hướng đều phải dùng. Kết quả chung gọn trong một câu: **không hướng nào đạt tiêu chí đã đặt trước**, và chính điều đó dạy được nhiều hơn một chiến thắng.

## 14.1 Luật chơi cho giai đoạn 2.0

Bốn quy tắc đặt ra trước khi chạy bất cứ thí nghiệm nào:

1. **Dữ liệu chỉ đến 30/10/2026.** Giai đoạn tiền ảo (từ 02/11/2026) là phần ngoài mẫu sạch nhất bạn có; dùng nó để chọn mô hình là phá hỏng nó.
2. **Giả thuyết và tiêu chí đạt được ghi vào `docs/RESEARCH_PLAN.md` trước khi chạy.** Mỗi yếu tố có chiều kỳ vọng ghi sẵn.
3. **Đếm số lần thử.** Đến hết giai đoạn này, số lần thử cộng dồn là hàng chục (3 biến thể P3, 5 cấu hình phân phối, 11 yếu tố P1, 9 yếu tố P2, 2 lần P7, 2 lần P2b). Một kết quả "đạt" duy nhất trong tương lai phải được xem với độ hoài nghi tương ứng (Chương 3).
4. **Không đổi cấu hình tiền ảo đang chạy.** Mọi ứng viên mới chỉ vào tiền ảo dưới dạng danh mục bóng, chạy song song.

:::luu-y
Quy tắc 4 rất đắt giá. Phép thử 3 tháng của `model_10` chỉ có ý nghĩa nếu cấu hình **đứng yên**. Phần lớn công việc ở các chương 14 và 15 được làm *xung quanh* nó, không *bên trong* nó.
:::

## 14.2 Công cụ đo: phân phối kết quả qua nhiều nhóm seed

Phát hiện đầu tiên của giai đoạn này nằm ở chính cách đo. Khi chạy lại `model_10` trên tập dữ liệu mở rộng, ba biến thể có RankIC gần như bằng nhau (0,045; 0,052; 0,049) nhưng tổng lợi nhuận của danh mục 5 mã chênh nhau tới 60 điểm phần trăm (+142% đến +202%). Phần chênh không đến từ dữ liệu, mà từ việc mô hình **được train lại**.

Công cụ `src/research/distribution.py` đo trực tiếp hiện tượng đó. Nó train walk-forward `model_10` mười lần, mỗi lần với một nhóm ba seed mới (các seed 1000–1029, không trùng seed đã dùng để chọn cấu hình), rồi chạy **mọi cấu hình danh mục trên cùng mười mô hình đó**.

{{fig:seed_range|<b>Hình 14.1.</b> Cùng một cấu hình tiền ảo (k = 5, R = 10, đệm 2, lớp rủi ro VN30 > MA200, vốn 10 triệu, lô chẵn), mười mô hình chỉ khác seed: tổng lợi nhuận ngoài mẫu từ +59% đến +187%. Con số "+155%" hay "+243%" nhắc ở Chương 9 chỉ là một điểm trên dải này.}}

Hệ quả cho cách so sánh: hai cấu hình có dải kết quả chồng lên nhau thì không thể so bằng hai con số rời. Thay vào đó **so theo cặp**: trên cùng một mô hình, cấu hình nào hơn, và hơn bao nhiêu lần trong mười. Ghép cặp triệt tiêu phần nhiễu chung do mô hình; phần còn lại kiểm bằng **kiểm định dấu** (nếu hai cấu hình ngang nhau, mỗi mô hình là một lần tung đồng xu).

| Cấu hình (vốn 10 triệu, lô chẵn) | Trung vị | Thấp nhất – cao nhất | So theo cặp với cấu hình đang chạy |
|---|---|---|---|
| k = 5, R = 10 (đang chạy) | +110% | +59% … +187% | – |
| k = 5, R = 5 (danh mục bóng) | +154% | +108% … +309% | hơn ở 9/10 mô hình, p = 0,02 |
| k = 5, R = 20 | +54% | +29% … +128% | thua 10/10 |
| k = 10, R = 10 | +110% | +77% … +126% | 4/10, p = 0,75; dải hẹp hơn |

R = 5 thắng R = 10 một cách nhất quán nên đây **không phải may mắn với seed**. Nhưng R = 5 được chọn sau khi nhìn chính giai đoạn dữ liệu này, nên kiểm định theo cặp chỉ loại được nhiễu của mô hình chứ không loại được thiên lệch do chọn cấu hình. Danh mục bóng `model_10_r5` đã chạy song song từ 02/11 để dữ liệu mới phân xử.

:::bai-hoc
**Kết quả của một chiến lược là một phân phối, không phải một con số.** Báo cáo trung vị và dải, so sánh theo cặp trên cùng mô hình, và nhớ rằng phép so theo cặp chỉ chữa được một loại sai lệch.
:::

## 14.3 P3: sai lệch sống sót, đo bằng cách thêm mã đã rời sàn

**Câu hỏi.** Tập mã nghiên cứu chỉ gồm 408 mã đang ở HOSE, nên bỏ sót đúng những mã tệ nhất: bị buộc huỷ niêm yết hoặc chuyển xuống UPCoM. Kết quả có lạc quan không, và lạc quan bao nhiêu?

**Dữ liệu.** VCI giữ lịch sử giá của mã đã huỷ niêm yết đầy đủ hơn KBS (ví dụ ROS: 1.148 phiên so với 34). Khó khăn là **không nguồn nào cho biết một mã từng niêm yết ở sàn nào vào lúc nào**: VCI chỉ ghi sàn cuối cùng (FLC, HAI, TGG từng ở HOSE nhưng nay ghi UPCoM). Cách giải: suy sàn theo từng quý từ hai dấu hiệu.

- **Biên độ giá.** HOSE ±7%, HNX ±10%, UPCoM ±15%. Một quý có từ hai phiên biến động trên 7,6% (không tính phiên đầu sau khi nghỉ dài) thì không phải HOSE.
- **Bước giá.** HOSE dùng bước 10 đồng và 50 đồng; HNX và UPCoM luôn dùng 100 đồng. Giá dưới 50.000 đồng mà từ 90% số phiên đóng cửa tròn 100 đồng thì không phải HOSE. Trong bốn quý gần nhất, tỉ lệ này là 0,8% ở mã HOSE so với 59% ở mã UPCoM.

Đo sai số trên các mã đã biết sàn: 2,4% số quý của mã UPCoM bị nhận nhầm là HOSE, và 3,3% số quý của mã HOSE bị coi là không phải HOSE (chủ yếu mã mới chuyển lên). Kết quả là 219 mã từng ở HOSE với 295 khoảng thời gian.

| | Như hiện tại | + mã đã rời HOSE | + chỉ tính khi mã đã ở HOSE |
|---|---|---|---|
| Số mã | 366 | 460 | 455 |
| RankIC ngoài mẫu | 0,045 | 0,052 | 0,049 |
| Lợi nhuận 10 phiên TB của dòng được thêm | – | −0,29% (cả tập +0,43%) | −0,29% |
| Tiền ảo: 10 triệu, lô chẵn | +189% | +202% | +142% |
| Không lớp rủi ro | +153% | +153% | +56% |

**Kết luận.** (1) Sai lệch sống sót có thật ở cấp tập mã: các mã bị bỏ sót yếu hơn trung bình khoảng 0,7 điểm phần trăm mỗi 10 phiên. (2) `model_10` **gần như không bị ảnh hưởng**: RankIC không giảm và trong 344 lệnh chỉ 12 lệnh mua một mã trước khi nó lên HOSE; chặn hẳn các lệnh này chỉ đổi lợi nhuận từ +188,9% thành +188,0%. (3) Phần lợi nhuận dao động từ +142% đến +202% đến từ việc train lại, không từ sai lệch sống sót, và đó là động lực làm công cụ ở mục 14.2.

## 14.4 P1: dòng tiền khối ngoại

**Dữ liệu.** VCI IQ có mua/bán của khối ngoại, room, tỉ lệ sở hữu, vốn hoá và dư mua/dư bán theo ngày, từ trước 2018, cho cả mã đã huỷ niêm yết (624/626 mã; VLB và BHA bị loại vì khoảng 4% số phiên có số liệu room vô lý). Tự doanh bị bỏ vì nguồn công khai chỉ có khoảng một năm lịch sử.

**Bước A: từng yếu tố** (khoảng giữ 10 phiên). Hai phát hiện nổi bật:

| Nhóm yếu tố | Trong mẫu (2018–03/2021) | Ngoài mẫu | Ý nghĩa |
|---|---|---|---|
| Khối ngoại mua ròng (4 biến thể) | Ngược chiều kỳ vọng, t từ −2 đến −3,5 | IC ≈ 0 | Chọn bằng quy tắc "t ≥ 2 trong mẫu" thì cả bốn đều được chọn, rồi thất bại ngoài mẫu |
| Áp lực lệnh đặt (`order_imb_5`, `unmatched_imb`) | t = 4,3 và 4,5 | t = 4,0 và 3,4 | Ổn định ở cả hai giai đoạn, nhưng đổi nhanh nên phí ăn hết |

**Bước B: thêm 11 yếu tố vào mô hình**, so theo cặp trên mười nhóm seed. RankIC **tăng** ở 9/10 nhóm (khoảng +15%), nhưng lợi nhuận của cấu hình tiền ảo **giảm** ở 7/10 nhóm. Nguyên nhân nằm ở chỗ RankIC tăng:

- 20% mã điểm thấp nhất có lợi nhuận vượt trội −0,58% mỗi 10 phiên (mô hình cũ −0,40%), tệ hơn ở 10/10 nhóm: mô hình mới nhận ra mã xấu **tốt hơn**.
- 20% mã điểm cao nhất không khá hơn (0,50% so với 0,53%).

Việt Nam không cho bán khống, nên danh mục chỉ mua không kiếm được tiền từ việc nhận ra mã xấu hơn.

:::bai-hoc
**RankIC đo cả tập mã, danh mục chỉ mua chỉ dùng đầu trên.** Với chiến lược chỉ được mua, thước đo cần theo dõi là lợi nhuận vượt trội của top k và top 20%. Từ P1, mọi báo cáo nghiên cứu ghi cả hai.
:::

## 14.5 P2 và P2b: chỉ số cơ bản đúng thời điểm

**Dữ liệu.** VCI IQ có báo cáo tài chính quý kèm **ngày công bố** (`publicDate`) cho 598 mã, tổng cộng 19.210 quý, kể cả mã đã huỷ niêm yết. Độ trễ công bố trung vị là 30 ngày sau cuối quý, 10% chậm nhất từ 69 ngày, và ổn định qua các năm. Mỗi yếu tố tại ngày t chỉ dùng báo cáo có ngày công bố **trước** t; dùng số liệu từ cuối quý là "biết trước" khoảng một tháng.

**Bước A.** Yếu tố nổi bật là `ep` (lợi nhuận 4 quý chia vốn hoá): IC ngoài mẫu 0,044 (t = 4,1), còn lời 6,8% mỗi năm sau phí. Hai yếu tố "bất ngờ lợi nhuận" (`sue`, `ni_yoy_eq`) cũng đứng vững ngoài mẫu. `bp` (vốn chủ sở hữu chia vốn hoá) không có tác dụng. Đây là yếu tố đơn lẻ tốt nhất từng tìm thấy trong dự án.

**Bước B, thất bại.** Thêm chín yếu tố cơ bản vào mô hình làm RankIC **thấp hơn ở 10/10** nhóm, top 20% thấp hơn ở 10/10, và lợi nhuận cấu hình tiền ảo thấp hơn ở 9/10. Điểm mô hình mới dựa nhiều vào `ep` (tương quan hạng tăng từ 0,09 lên 0,34), dù hai tín hiệu gần như độc lập và lẽ ra gộp lại phải tốt hơn.

**P2b: thử chữa.** Giả thuyết đầu: giá trị thô của P/E trôi theo chu kỳ thị trường, nên ngưỡng cây quyết định học được không dùng lại được. Cách chữa: đưa vào dạng **thứ hạng trong ngày**. Kết quả: tệ y như trước (RankIC không cao hơn ở nhóm seed nào, 0/10), nên **giả thuyết bị bác bỏ**. Khả năng cao hơn, chưa kiểm tra: đặc trưng gần như cố định suốt một quý được LightGBM dùng như "chứng minh thư" của từng mã để học thuộc mã nào đã tốt trong ba năm train.

Cách chữa thứ hai, **kết hợp tuyến tính** (hạng của điểm mô hình + 0,5 × hạng của `ep`, không train): RankIC cao hơn ở 10/10 nhóm, nhưng phần tăng nằm ở giữa và đáy bảng xếp hạng nên lợi nhuận danh mục không đổi (5/10). Một điểm nhất quán qua cả P2 và P2b: chỉ số cơ bản luôn giúp danh mục **giữ 20 phiên** (thắng 9/10 nhóm), hợp lý vì đây là tín hiệu chậm trong khi mô hình được train cho 10 phiên.

:::bai-hoc
**Một yếu tố tốt khi đứng riêng chưa chắc làm mô hình tốt hơn.** Cách đưa yếu tố vào mô hình quan trọng ngang với bản thân yếu tố, và cả hai đều phải đo bằng chất lượng đầu bảng xếp hạng.
:::

## 14.6 P7: ràng buộc ngành

**Giả thuyết.** Top 5 theo điểm dễ dồn vào một ngành đang có sóng; giới hạn số mã mỗi ngành giảm rủi ro tập trung. Dữ liệu ngành ICB cấp 2 (19 nhóm) từ VCI, có cho 454/455 mã.

**Kết quả.** Mô hình vốn đã chọn khá phân tán: chỉ 15% số ngày có từ ba mã cùng ngành trở lên trong top 5. Giới hạn 2 mã mỗi ngành gần như không có tác dụng. Giới hạn 1 mã mỗi ngành cải thiện mọi chỉ số theo đúng hướng (lợi nhuận +11%, MaxDD thấp hơn ở 8/10, Sharpe cao hơn ở 6/10) nhưng **trượt tiêu chí Sharpe** (cần 7/10). Không nới tiêu chí sau khi đã thấy kết quả.

**Một lỗi thiết kế do test bắt được.** Bản đầu tính vùng đệm (tập mã được giữ) trên bảng xếp hạng gốc. Mã được mua nhờ ràng buộc ngành vì thế nằm ngoài top gốc và bị bán ngay ở lần xét lại sau, khiến danh mục mua bán liên tục. Sửa: tính vùng đệm trên bảng xếp hạng **đã áp ràng buộc**.

## 14.7 Bảng tổng kết và bài học

| Hướng | Kết quả | Điều học được |
|---|---|---|
| P3: mã đã rời sàn | `model_10` vững; sai lệch có thật ở cấp tập mã | Biến động do train lại lớn hơn tác động của dữ liệu thêm |
| P1: khối ngoại | Không đạt | RankIC tăng nhưng chỉ ở đáy; vô dụng khi chỉ được mua |
| P2, P2b: chỉ số cơ bản | Không đạt | Yếu tố mạnh đứng riêng vẫn làm hỏng mô hình; giả thuyết sai cũng là kết quả |
| P7: ngành | Không đạt | Mô hình vốn đã phân tán; không nới tiêu chí sau khi thấy kết quả |

Bốn hướng không đạt không có nghĩa là thất bại. Chúng cho biết `model_10` khá vững: bỏ sót mã đã huỷ niêm yết không làm hỏng nó, thêm dữ liệu khối ngoại không giúp nó, và nó không có vấn đề tập trung ngành. Quy trình đủ chặt để không tự lừa mình là kết quả thực của giai đoạn này.

Còn hai hướng chưa làm, mỗi hướng là một lần thử mới phải ghi trước: mô hình riêng cho khoảng giữ 20 phiên có thêm chỉ số cơ bản, và hàm mất mát chú trọng đầu bảng xếp hạng (LambdaRank).

## 14.8 Bài tập chương 14

:::bai-tap
**Bài 14.1 [code].** Chạy `bt11_phan_phoi_seed.py`. (a) Vì sao so rời cho R5 hơn R10 ở 76% số cặp, còn so theo cặp cho 9/10? (b) Tính xác suất thấy một cấu hình hơn ở đúng 9/10 mô hình hoặc nhiều hơn nếu hai cấu hình thật ra ngang nhau, rồi đối chiếu với p = 0,021 của chương.

**Bài 14.2.** P1 cho RankIC tăng nhưng lợi nhuận giảm. Thiết kế một thước đo duy nhất thay cho RankIC mà phản ánh đúng việc "chỉ mua top 5", và nêu một nhược điểm của nó.

**Bài 14.3.** Ngày công bố của báo cáo quý thường **sau** ngày kết thúc quý khoảng 30 ngày. Giải thích vì sao dùng số liệu quý từ ngày kết thúc quý làm `ep` trông tốt hơn thực tế, và vì sao dùng ngày công bố của *bản đang lưu* (chứ không phải bản công bố đầu tiên) vẫn còn một rủi ro nhỏ.

**Bài 14.4.** Viết tiêu chí đạt (trước khi chạy) cho thí nghiệm "mô hình riêng khoảng giữ 20 phiên có thêm chỉ số cơ bản". Nêu thước đo, ngưỡng, số nhóm seed, và việc gì sẽ không được làm sau khi thấy kết quả.
:::
