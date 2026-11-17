# Phụ lục A. Lời giải bài tập

Kết quả của các bài **[code]** chạy ngày 06/11/2026. Khi dữ liệu được cập nhật, chữ số cuối có thể lệch nhẹ. Bài mở (thiết kế, viết kế hoạch) có gợi ý thay cho đáp án duy nhất.

## Chương 1

**Bài 1.1.** Ví dụ: *"Nếu một mã nằm trong 20% mã có độ biến động 60 phiên thấp nhất, thì lợi nhuận 20 phiên tới của nó cao hơn trung vị tập mã, vì nhà đầu tư cá nhân ưa mã biến động mạnh nên trả giá quá cao cho chúng. Đo bằng RankIC và lợi nhuận vượt trội của nhóm. Bác bỏ nếu t trong mẫu < 2."* Một giả thuyết tốt có cơ chế, có cách đo và có ngưỡng bác bỏ viết trước.

**Bài 1.2.** Ví dụ ba quyết định:
- **Đổi nhãn sang mở cửa → mở cửa.** Làm ngược lại thì mô hình học dự báo cú nhảy qua đêm không giao dịch được; mọi kết quả lạc quan khoảng 1–2,6% mỗi lệnh với mã đột biến.
- **Điền phiên trước khi tính đặc trưng.** Không điền thì thanh khoản của khoảng 10% số mã bị phóng đại nhiều lần, các mã gần như không mua bán được lọt vào danh mục.
- **Tiền ảo dùng 10 triệu, chỉ lô chẵn.** Dùng 2 triệu thì danh mục gần như không mua được gì (trung bình 0,4 mã), phép thử vô nghĩa.

**Bài 1.3.** Thứ tự trong `daily_run.py`: kiểm tra lần chạy trùng → tính cảnh báo sức khoẻ → ghi `runs` trạng thái `running` → cập nhật danh sách mã → tải giá → tạo đặc trưng → tạo dữ liệu nghiên cứu → xử lý tiền ảo (`live.daily`) → gửi báo cáo → cập nhật `runs` → sao lưu nếu thành công. Các điểm làm lần chạy dừng: quá 10% số mã tải lỗi (`RuntimeError`); mọi ngoại lệ khác (ghi `failed`, gửi Telegram). Không có phiên mới thì ghi `skipped`, không dừng bằng lỗi.

## Chương 2

**Bài 2.1.** Tham chiếu 23.450: 23.450 × 1,07 = 25.091,5 → làm tròn xuống bước 50 → **trần 25.050**; 23.450 × 0,93 = 21.808,5 → làm tròn lên bước 50 → **sàn 21.850**. Tham chiếu 9.980: 10.678,6 nằm trên 10.000 nên bước 50 → **trần 10.650**; 9.281,4 dưới 10.000 nên bước 10 → **sàn 9.290**.

**Bài 2.2.** Mua 10 triệu: phí 15.000 đ. Bán 10 triệu: phí 15.000 + thuế 10.000 đ. Tổng **40.000 đ = 0,40%**. 25 vòng mỗi năm ≈ **10%** vốn mỗi năm. Con số 14,8% của R = 5 ở Chương 9 cao hơn vì có thêm trượt giá lô lẻ và đổi nhiều hơn.

**Bài 2.3.** Mỗi mã 5 triệu. Mã 25.000: 5.000.000 / (25.000 × 1,0015) = 199,7 → 199 → lô chẵn **100 cổ phiếu**, tốn 2.500.000 + 3.750 phí = 2.503.750 đ. Mã 60.000: 83,2 → 83 → **0 lô**, không mua. Tiền mặt còn **7.496.250 đ**. Đúng như test `test_round_lots_and_t2`: chỉ có `{"A": 100}`.

**Bài 2.4.** Với mọi lệnh bán trong backtest xảy ra đúng phiên T+2, so giá mở cửa T+2 với giá đóng cửa T+2 (đại diện phiên chiều) hoặc giá mở cửa T+3. Trung bình chênh lệch có dấu là sai số. Với R = 10, luật T+2 chỉ "cắn" khi mã vừa mua đã phải bán trong 2 phiên, tức gần như chỉ khi lớp rủi ro chuyển sang "đứng ngoài" ngay sau ngày mua. Số lệnh như vậy rất ít, nên ảnh hưởng nhỏ.

**Bài 2.5.** 30.000 / 1,2 = **25.000 đ**. Giá quá khứ bị nhân với 25/30. Một mã thực tế giao dịch 22.000 đ năm 2019 có thể hiện ra khoảng 18.300 đ trên chuỗi điều chỉnh, nên lọt qua bộ lọc "≤ 20.000 đ", dù khi đó 2 triệu không mua nổi 100 cổ phiếu của nó.

## Chương 3

**Bài 3.1.** Tổng: 1,5 × 0,5 − 1 = **−25%**. Trung bình cộng mỗi kỳ: (50% − 50%) / 2 = **0%**. Trung bình nhân: √0,75 − 1 = **−13,4%**. Tài sản của bạn đi theo trung bình nhân. Chênh lệch giữa hai loại trung bình tăng theo phương sai.

**Bài 3.2.** μ<sub>năm</sub> = 0,05% × 250 = **12,5%**; σ<sub>năm</sub> = 1,5% × √250 = **23,7%**; Sharpe = **0,53**.

**Bài 3.3.** t ngây thơ = 0,04 / 0,15 × √1.400 = **9,98**. Mẫu không chồng lấn: N = 140, t = 0,04 / 0,15 × √140 = **3,16**.

**Bài 3.4.** Kết quả `bt03_rui_ro_vn30.py`:

```output
Giai đoạn 2018-01-02 → 2026-11-06 (8.8 năm)
Tổng lợi nhuận 86.0%, CAGR 7.3%
Độ biến động năm hoá 20.8%, Sharpe (lãi suất phi rủi ro = 0) 0.44
MaxDD -48.1%: đỉnh 2018-04-09 → đáy 2020-03-31
Phiên |z| > 4: thực tế 12, nếu phân phối chuẩn chỉ kỳ vọng 0.14
Độ nhọn dư (excess kurtosis) 4.2; phân phối chuẩn = 0
Tổng log-return 0.6205 → exp − 1 = 86.0% (khớp tổng lợi nhuận ở trên)
```

Phần mở rộng:

```python
downside = np.sqrt((np.minimum(ret, 0) ** 2).mean())
sortino = ret.mean() / downside * np.sqrt(250)                 # 0,60
calmar = cagr / abs(drawdown.min())                            # 0,15
yearly = close.groupby(close.index.year).last().pct_change()   # năm đầu tính từ giá đầu kỳ
```

Lợi nhuận VN30 từng năm: 2018 −13,9%; 2019 +2,8%; 2020 +21,8%; 2021 +43,4%; **2022 −34,5% (tệ nhất)**; 2023 +12,6%; 2024 +18,9%; 2025 +51,0%; 2026 −9,1% (đến 06/11).

**Bài 3.5.** Kỳ vọng **5** chiến lược đạt; xác suất có ít nhất một: 1 − 0,95<sup>100</sup> = **99,4%**.

**Bài 3.6.** Từng bước của `deflated_sharpe`:
1. bỏ giá trị thiếu; chuỗi quá ngắn hoặc không biến động thì trả NaN;
2. Sharpe theo ngày SR = trung bình / độ lệch chuẩn;
3. SR<sub>0</sub> = độ lệch chuẩn của Sharpe giữa các lần thử × kỳ vọng giá trị lớn nhất của N biến chuẩn (công thức có hằng số Euler–Mascheroni);
4. g<sub>3</sub>, g<sub>4</sub> là độ lệch và độ nhọn (độ nhọn của phân phối chuẩn bằng 3);
5. mẫu số √(1 − g<sub>3</sub>·SR + (g<sub>4</sub> − 1)/4·SR²) là sai số chuẩn của Sharpe khi phân phối không chuẩn;
6. DSR = Φ((SR − SR<sub>0</sub>)·√(T − 1) / mẫu số).

Khi g<sub>3</sub> < 0 và SR > 0, hạng −g<sub>3</sub>·SR dương làm mẫu số lớn hơn, z nhỏ hơn, DSR thấp hơn. Lỗ lớn đột ngột làm Sharpe ước lượng kém tin cậy. Độ nhọn cao cũng vậy.

## Chương 4

**Bài 4.1.** Các cách nhìn trước tương lai với báo cáo tài chính:
1. gắn số liệu theo ngày kết thúc quý thay vì ngày công bố;
2. dùng số đã điều chỉnh hoặc kiểm toán lại sau này thay vì số công bố lần đầu;
3. dùng số cổ phiếu hiện tại để tính vốn hoá quá khứ;
4. tính lợi nhuận 4 quý gần nhất bằng một quý chưa công bố;
5. cơ sở dữ liệu chỉ còn doanh nghiệp đang niêm yết.

Cách tránh: lưu ngày công bố; ghép bằng `merge_asof` hướng về quá khứ cộng thêm độ trễ; lưu số "công bố lần đầu"; chạy phép thử cắt dữ liệu cho yếu tố mới.

**Bài 4.2.** Kết quả `bt04_phien_thieu.py`:

```output
Trung vị tỷ lệ phiên thiếu: 0.4%
Số mã thiếu trên 20% số phiên: 47/409
symbol  sessions missing
   TTE      1884     65%
   DTT      2199     64%
   CLW      2196     58%
   ...
DTT: chỉ có 8/20 phiên gần nhất có giao dịch
  TB 20 dòng có giao dịch (sai): 6 triệu đồng/phiên
  TB 20 phiên theo lịch (đúng):  2 triệu đồng/phiên
```

Phần mở rộng: trong 60 phiên gần nhất có **22 mã** với trên một nửa số phiên không giao dịch (ví dụ BTT, CLW, DAT, DTT…), và **không mã nào** trong số đó đạt ngưỡng thanh khoản 1 tỷ đồng. Bộ lọc hoạt động đúng, vì `avg_value20` được tính trên chuỗi đã điền phiên.

**Bài 4.3.** Danh mục ngẫu nhiên gần như chắc chắn **tệ hơn**, vì tập mã có thêm những mã sau đó bị huỷ niêm yết, thường sau một giai đoạn giảm mạnh. Với `model_10`, lợi nhuận tuyệt đối cũng giảm. Khoảng cách so với ngẫu nhiên có thể **tăng** nếu mô hình (ưa mã biến động thấp, quán tính tốt) né được phần lớn các mã đó. Không đoán được độ lớn nếu không làm dự án P3.

**Bài 4.4.**
- Ngày thiếu hoặc ở tương lai: dữ liệu hỏng hoặc giả, có thể đưa thông tin "tương lai" vào.
- Giá ≤ 0, khối lượng âm: giá trị hỏng, sai đơn vị.
- Phiên không có giá: dòng rỗng.
- `high/low` mâu thuẫn **hàng loạt**: nguồn đổi định dạng, sai cột, sai đơn vị.

Không chặn khi chỉ có 1 phiên, vì dữ liệu thật có lác đác phiên như vậy (tối đa khoảng 1,2%). Một quy tắc chặt đã chặn nhầm 299/411 file, và `clean_ohlc` đã xử lý được các phiên lẻ đó.

**Bài 4.5.** `1e9` → chuỗi `'1e9'`; `0.15` → số thực; `yes` → `True`; `2026-11-06` → kiểu `date`; `"0123"` → chuỗi `'0123'`; `0123` → số nguyên **83** (hệ bát phân).

## Chương 5

**Bài 5.1.** Kết quả `bt05_danh_gia_yeu_to.py` (IC trung bình; t không chồng lấn):

| Yếu tố, giữ | Trong mẫu | Ngoài mẫu | Nhận xét |
|---|---|---|---|
| `low_vol`, 20 | +0,029; t +0,9 (t ngây thơ +3,9) | +0,058; t +2,0 (t ngây thơ +8,5) | Chỉ tốt ngoài mẫu; t ngây thơ gấp khoảng 4 lần |
| `rev_1w`, 5 | +0,018; t +1,9 | +0,021; t +2,5 | Có thật, nhưng xem Bài 5.3 |
| `value_spike`, 5 | −0,009; t −2,2 | −0,019; t −3,8 | Xấu ổn định |
| `mom_12_1`, 20 | +0,036; t +0,7 | +0,003; t −0,1 | Mất hẳn ngoài mẫu |
| `max_rev`, 20 | +0,025; t +1,6 | +0,042; t +2,1 | Tốt lên ngoài mẫu |
| `high_52w`, 20 | +0,048; t +1,4 | +0,036; t +1,1 | Dương nhưng không đủ mạnh |

Các con số khớp với `docs/RESEARCH_PLAN.md` đến chữ số thứ hai hoặc thứ ba; phần lệch nhỏ đến từ dữ liệu mới thêm.

**Bài 5.2.** Ngoài mẫu, giữ 20 phiên:
- `low_vol`: tốt nhất là **nhóm 4** (+0,19%); nhóm 5 khoảng 0%; nhóm 1 −0,32%.
- `max_rev`: tốt nhất là **nhóm 3** (+0,27%); nhóm 5 −0,27%.

Cả hai yếu tố có IC dương chủ yếu nhờ **nhóm tệ nhất rất tệ**. Một danh mục chỉ mua 20% mã đầu bảng gần như không thắng trung bình. Chúng hữu ích để **loại** mã hơn là để **chọn** mã.

**Bài 5.3.** Mỗi kỳ 5 phiên: 0,79 × 0,4% = 0,316%. 50 kỳ mỗi năm → khoảng **15,8% mỗi năm**. Để hoà vốn, nhóm 5 phải vượt trung bình ít nhất khoảng 0,32% mỗi kỳ. Thực tế ngoài mẫu nhóm 5 của `rev_1w` chỉ được −0,14% mỗi kỳ (nhóm 4 tốt nhất, +0,07%). Kết luận khớp nghiên cứu: sau phí lỗ khoảng −17% đến −23% mỗi năm.

**Bài 5.4.** Mẫu tiêu chí viết trước: *"Chọn yếu tố nếu, trong mẫu, giữ 10 hoặc 20 phiên: t ≥ 2 theo chiều kỳ vọng và nhóm 5 sau phí > 0. Nếu không đạt, ghi kết quả vào `RESEARCH_PLAN.md` và không thử biến thể khác của cùng ý tưởng quá 2 lần."* Câu cuối giới hạn số lần thử.

**Bài 5.5.** Các cách hợp lệ:
- đánh giá `low_vol` trên dữ liệu **sau ngày 02/11/2026** (giai đoạn tiền ảo) với tiêu chí viết từ hôm nay;
- kiểm tra trên một thị trường khác chưa nhìn (HNX, UPCoM);
- thêm một danh mục ảo bóng dùng `low_vol`.

Cách **không** hợp lệ: chia lại dữ liệu 2018–2026 theo mốc khác cho đến khi `low_vol` đạt.

## Chương 6

**Bài 6.1.** Nhãn cũ đo từ giá đóng cửa t, nên gồm cả khoảng từ đóng cửa t đến mở cửa t+1. Với mã vừa đột biến, khoảng này trung bình +1,1% đến +2,6%, tức gần đủ ngưỡng 2% ngay từ đầu, chỉ nhờ cú nhảy qua đêm. Nhãn mới bắt đầu từ giá mở cửa t+1, **sau** cú nhảy, nên chỉ đo phần lợi nhuận mua được thật, và ảo ảnh biến mất.

**Bài 6.2.**
1. `rolling(20, center=True)` dùng 10 phiên tương lai.
2. z-score dùng trung bình và độ lệch chuẩn của **cả chuỗi**, gồm tương lai.
3. `bfill()` lấp chỗ trống bằng giá trị **sau đó**.
4. `close.shift(5) / close - 1` không phải lợi nhuận tương lai mà là lợi nhuận quá khứ đảo dấu: sai về logic. Đúng phải là `close.shift(-5) / close - 1`, và cột này tuyệt đối không được nằm trong danh sách đặc trưng.
5. Ngoài ra, nhãn tính từ giá đóng cửa là sai theo Chương 6.1.

**Bài 6.3.** Kết quả, trên FPT:

```output
feature_ok     tương quan với lợi nhuận 10 phiên tới: +0.001 | phép thử báo rò rỉ: False
feature_leaky  tương quan với lợi nhuận 10 phiên tới: -0.536 | phép thử báo rò rỉ: True
```

z-score trên toàn chuỗi: tương quan **−0,138**, phép thử **báo rò rỉ**. Rò rỉ "nhẹ" hơn `center=True` nhưng vẫn bị bắt, vì thêm dữ liệu tương lai làm đổi trung bình và độ lệch chuẩn, nên đổi giá trị quá khứ.

**Bài 6.4.** Nhãn ngày t dùng giá mở cửa từ t+1 đến t+1+h, tức trải dài **h + 1 phiên** sau t. Bỏ h + 1 phiên cuối của tập train thì nhãn của ngày train cuối cùng kết thúc ở phiên s − 1, ngay trước phiên test đầu tiên s. Nếu chỉ bỏ h phiên, nhãn đó dùng giá mở cửa của chính phiên s, tức một mẩu thông tin của tập test.

**Bài 6.5.**
1. Xáo trộn đưa các dòng **tương lai** vào tập train: mô hình học được mức thị trường, chế độ của từng giai đoạn.
2. Nhãn chồng lấn: hai ngày liền nhau gần như cùng nhãn. Một ngày ở train, ngày kế ở test là gần như học thuộc.
3. Tương quan mặt cắt ngang: các mã khác của **cùng ngày** ở tập train tiết lộ biến động chung của ngày đó cho dòng ở tập test.

## Chương 7

**Bài 7.1.** Kết quả `bt07_walk_forward.py` có **12 fold**, mỗi fold đệm 11 phiên, train 106–170 nghìn dòng. Fold 12 test từ 21/09/2026 đến 06/11/2026, chỉ khoảng 1,5 tháng (6.835 dòng), vì dữ liệu dừng ở hôm nay. 11 phiên cuối chưa có nhãn 10 phiên (`fwd_ret_10` là NaN), nên không đánh giá được.

**Bài 7.2.** Các luật: xem bảng mục 7.2. Thêm những giả định còn lạc quan:
- khớp toàn bộ ở giá mở cửa dù phiên ATO có thể ít khối lượng;
- không có chênh lệch mua/bán;
- cổ tức tiền nằm sẵn trong giá điều chỉnh nhưng **thuế cổ tức 5%** không bị trừ;
- tập mã lấy theo danh sách hiện tại.

Có một giả định **thận trọng**: tiền mặt không được tính lãi.

**Bài 7.3.** Ví dụ: *"Khớp ở (O + H + L + C) / 4 của phiên t+1. Bỏ chiến lược nếu trung vị họ 12 cấu hình không còn thắng VN30, hoặc giảm quá một nửa so với khớp ở giá mở cửa."* Điểm mấu chốt là ngưỡng được viết trước khi chạy.

**Bài 7.4.** Một vị thế, khoảng 70 lệnh: mỗi lệnh chiếm 100% vốn nên kết quả tổng dao động rất mạnh theo vài lệnh. Năm mã, xét lại mỗi 10 phiên trong 5,6 năm: khoảng 140 kỳ × 5 mã. Số lần đặt cược lớn hơn nhiều và lại đa dạng hoá trong từng kỳ. Độ lệch chuẩn của kết quả trung bình giảm theo khoảng 1/√N.

**Bài 7.5.** Ngoài đời, mỗi lần chạy là một tiến trình mới: trạng thái được ghi ra cơ sở dữ liệu dạng JSON rồi nạp lại hôm sau. Lưu/nạp giữa chừng trong test bắt được lỗi tuần tự hoá: mất lệnh chờ, đổi kiểu khoá (số nguyên thành chuỗi), đếm sai số phiên đã giữ (ảnh hưởng T+2), hoặc mất phiên xét lại gần nhất.

## Chương 8

**Bài 8.1.** Mỗi fold có 100–170 nghìn dòng. Lá có ít nhất 500 dòng buộc mỗi quy tắc phải được hỗ trợ bởi rất nhiều quan sát, nên nhiễu triệt tiêu bớt. Với 20 dòng mỗi lá, cây học các mẫu ngẫu nhiên. Dự đoán: dừng sớm sớm hơn và RankIC ngoài mẫu thấp hơn hoặc dao động mạnh hơn. Kiểm tra bằng cách sửa `PARAMS` trong bản sao của Bài 8.3.

**Bài 8.2.** Kết quả `bt08_chat_luong_mo_hinh.py`:

```output
  model_10   RankIC +0.044 | t +3.5 | IC > 0: 61%
  low_vol    RankIC +0.044 | t +2.5 | IC > 0: 56%
  mom_12_1   RankIC +0.005 | t +0.2 | IC > 0: 53%
  low_price  RankIC +0.002 | t +0.3 | IC > 0: 48%
  rev_1w     RankIC -0.000 | t +0.4 | IC > 0: 50%
model_10 theo năm: 2021: +0.024, 2022: +0.056, 2023: +0.018, 2024: +0.005, 2025: +0.065, 2026: +0.106
model_10, lợi nhuận vượt trội theo nhóm: 1: -0.38%, 2: -0.20%, 3: -0.04%, 4: +0.17%, 5: +0.44%
```

Năm yếu nhất là **2024** (0,005). Gợi ý tìm hiểu: năm đó VN30 tăng nhờ nhóm nhỏ mã vốn hoá lớn (Chương 9), trong khi khác biệt giữa các mã vừa và nhỏ ít mang thông tin.

**Bài 8.3.** Kết quả `bt08b_train_mot_fold.py`: trung bình 11 fold, **0,0422** (đủ 39 đầu vào) so với **0,0385** (bỏ 2 đặc trưng thị trường); số cây trung vị 18 và 15. Với bộ **chỉ 2 đặc trưng thị trường**, mọi mã trong ngày nhận cùng một điểm, nên RankIC **không xác định** (không có thứ hạng để tương quan), và mô hình dừng sau **1 cây**. Đó là bằng chứng trực tiếp rằng đặc trưng thị trường chỉ có ích qua tương tác.

**Bài 8.4.** Dừng ở 15–18 cây nghĩa là sau vài chục bước, mỗi cây mới chỉ học thêm nhiễu: tín hiệu yếu và đơn giản. Nếu một ngày mô hình dừng ở 900 cây, nghi ngờ theo thứ tự: rò rỉ (đặc trưng chứa tương lai, nhãn lọt vào đặc trưng); tập kiểm định dừng sớm chồng lấn tập train (mất khoảng đệm); nhãn bị tính sai; tốc độ học bị đổi quá nhỏ.

**Bài 8.5.** Gợi ý: *"Chọn thời điểm nghĩa là đoán cả thị trường lên hay xuống. Trong 8 năm, thị trường chỉ đổi xu hướng lớn vài chục lần, nên mô hình có rất ít ví dụ để học, giống học lái xe chỉ với vài chục lần cầm lái. Trong khi đó, xếp hạng mã có hàng trăm so sánh mỗi ngày. Mô hình phức tạp với ít ví dụ sẽ học thuộc những lần đổi xu hướng cũ, không đoán được lần mới. Quy tắc đơn giản như 'đứng ngoài khi giá dưới trung bình 200 phiên' không đoán đúng hơn, nhưng tránh được những đợt giảm kéo dài, nên được dùng như dây an toàn chứ không phải động cơ."*

## Chương 9

**Bài 9.1.** Đệm 2 → vùng giữ là top 4: C, A, D, B. A và B đều trong vùng → **giữ nguyên, 0 lệnh**. Đệm 1 → vùng giữ là top 2: C, A → bán B, mua C → **2 lệnh**. Vùng đệm tiết kiệm một vòng mua bán (khoảng 0,4% của nửa danh mục) trong khi B (hạng 4) gần như tốt ngang C.

**Bài 9.2.** Ví dụ với R = 10, đệm 2: 10,48 × 0,4% = **4,19%**, so với báo cáo **4,23%**. Hai con số gần nhau vì chi phí xấp xỉ bằng vòng quay × chi phí một vòng. Chúng không bằng nhau vì: vòng quay chỉ đếm giá trị **mua**, trong khi phía bán chịu phí cộng thuế trên giá trị bán (khác giá trị mua do lãi/lỗ); cả hai được chia cho giá trị danh mục **trung bình**; danh mục ở thời điểm đứng ngoài thị trường vẫn được tính vào trung bình.

**Bài 9.3.** IR danh nghĩa = 0,044 × √(360 × 25) = 0,044 × 94,9 ≈ **4,2**. Muốn IR thực tế bằng 1, cần TC ≈ 1 / 4,2 ≈ **0,24**. TC thấp vì: chỉ mua (không bán khống được); chỉ 5 trong 360 mã được dùng; các lần đặt cược tương quan với nhau; chi phí; lớp rủi ro làm danh mục đứng ngoài nhiều tháng.

**Bài 9.4.** Với chuỗi thật (1.405 phiên, Sharpe ngày 0,066, độ lệch −0,19, độ nhọn 8,5, độ phân tán Sharpe giữa các lần thử 0,026): Deflated Sharpe còn ≥ 0,95 khi thử tối đa **2 cấu hình**; đến 3 cấu hình đã còn 0,949. Hàm ý: với tín hiệu cỡ này, gần như không được phép "thử nhiều" trên cùng một giai đoạn. Sau khoảng 300 lần thử, chỉ dữ liệu mới mới khôi phục được độ tin cậy.

**Bài 9.5.** Mẫu kế hoạch: danh mục `model_10_r5` giống hệt `model_10` nhưng R = 5; chạy song song từ ngày bắt đầu; sau 3 tháng so lợi nhuận sau phí, chi phí thực tế và số lệnh không khớp. Tiêu chí viết trước: *"Chỉ đổi cấu hình chính sang R = 5 nếu `model_10_r5` hơn `model_10` ít nhất 3 điểm phần trăm sau phí và chi phí thực tế không vượt 1,5 lần mô phỏng; nếu không, giữ R = 10."*

**Bài 9.6.** VN30 tính theo vốn hoá, nên vài mã rất lớn tăng mạnh trong 2024–2025 kéo cả chỉ số. Danh mục đều trọng số cho mã vừa và nhỏ tỷ trọng ngang mã lớn, nên không hưởng đợt tăng đó (50 mã thanh khoản nhất chia đều chỉ +3,4%). So sánh đều trọng số với chỉ số vốn hoá là so hai chiến lược khác nhau. Muốn tách tác dụng của tín hiệu, cần mốc có cùng cách đánh trọng số, ví dụ danh mục ngẫu nhiên cùng cấu hình.

## Chương 10

**Bài 10.1.** Ngày 06/11: danh mục `etf` **+3,23%**, trong khi FUEKIV30 từ giá mở cửa 03/11 (12.500 đ) đến giá đóng cửa 06/11 (12.980 đ) tăng **+3,84%**. Chênh lệch đến từ: 1.236.875 đ (12,4% vốn) nằm ngoài thị trường vì phải mua tròn lô (700 chứng chỉ quỹ); và phí mua 13.125 đ. Kiểm tra: 700 × 12.980 + 1.236.875 = 10.322.875 đ, đúng giá trị trong sổ.

**Bài 10.2.** Gợi ý kế hoạch:
- **Chỉ số chính:** RankIC thực tế (đo được mỗi ngày bất kể lớp rủi ro). Sau ít nhất 40 ngày có nhãn: trung bình > 0,02 và trên 55% số ngày dương → tín hiệu còn sống. Trung bình ≤ 0 → xem lại mô hình.
- **Chỉ số phụ:** một danh mục bóng **không có lớp rủi ro** để đo khả năng chọn mã trong thị trường giảm.
- **Quyết định:** chỉ cân nhắc tiền thật khi có cả lệnh thật đã khớp (để đo trượt giá) **và** RankIC đạt. Nếu lớp rủi ro vẫn đóng, kéo dài giai đoạn tiền ảo thay vì hạ tiêu chí.

**Bài 10.3.**

```python
def test_health_three_failures():
    conn = _runs([("2026-11-03T15:30:00+07:00", "success"),
                  ("2026-11-04T15:30:00+07:00", "failed"),
                  ("2026-11-05T15:30:00+07:00", "failed"),
                  ("2026-11-06T15:30:00+07:00", "failed")])
    warnings = health_warnings(conn, pd.Timestamp("2026-11-06"))
    assert any("3 lần" in w for w in warnings)
```

**Bài 10.4.**
- **Ổ đĩa đầy:** ghi file hỏng, sao lưu thất bại → kiểm tra dung lượng trống trong cảnh báo sức khoẻ.
- **Đồng hồ hoặc múi giờ sai:** mốc 15:00 và ngày phiên tính sai → mọi mốc thời gian dùng `Asia/Ho_Chi_Minh` rõ ràng; bật đồng bộ giờ của Windows.
- **Tài khoản Windows bị chiếm:** token Telegram bị lấy → đổi token định kỳ, mã hoá ổ đĩa (BitLocker), mật khẩu mạnh.
- **Mất điện khi đang ghi:** file Parquet dở dang → ghi ra file tạm rồi đổi tên (như `save_pickle` đang làm).

**Bài 10.5.** Pickle lưu cả "công thức dựng lại đối tượng", và công thức đó có thể là một lời gọi hàm tuỳ ý (qua `__reduce__`), nên nạp pickle lạ là chạy mã lạ. Mã băm đi kèm bảo vệ trường hợp **chỉ file mô hình** bị thay hoặc hỏng (do công cụ khác, do tải nhầm, do lỗi đĩa). Nó **không** bảo vệ trước kẻ ghi được cả hai file, vì kẻ đó tính lại được mã băm. Muốn mạnh hơn: dùng HMAC với khoá bí mật để ngoài thư mục dự án, hoặc lưu mô hình ở định dạng không chạy mã (LightGBM có định dạng văn bản riêng).

## Chương 11

**Bài 11.1.** Ví dụ test: (1) với mọi cột tương lai `fwd_*`, khẳng định không nằm trong danh sách đặc trưng; (2) phép thử cắt dữ liệu cho mọi đặc trưng mới; (3) với mọi lệnh trong backtest, khẳng định ngày khớp > ngày tín hiệu.

**Bài 11.2.** Gợi ý vài cơ chế:
- giá điều chỉnh làm mã có cổ tức cổ phiếu trông rẻ trong quá khứ;
- khối lượng có hoặc không gồm giao dịch thoả thuận làm tín hiệu dòng tiền sai;
- mã chuyển sàn mang biến động ±10–15% của sàn cũ;
- phiên tham chiếu sai sau ngày nghỉ dài làm sai đặc trưng trần/sàn.

## Chương 14

**Bài 14.1.** Kết quả chạy `bt11_phan_phoi_seed.py` (17/11/2026):

```output
Tổng lợi nhuận mỗi nhóm seed (cùng cấu hình, chỉ khác mô hình được train):
group         g0   g1   g2   g3   g4   g5   g6   g7   g8   g9
config
k5 R5 VN30   161  207  123  180  147  205  108  138  309  125
k5 R10 VN30   59  166  113   87  106  152   61  103  145  187
  k5 R5 VN30: nhỏ nhất +108%, trung vị +154%, lớn nhất +309%
  k5 R10 VN30: nhỏ nhất +59%, trung vị +110%, lớn nhất +187%

So rời (A của mô hình i với B của mô hình j ≠ i): A hơn B ở 76% số cặp
So theo cặp (cùng mô hình): A hơn B ở 9/10 mô hình, chênh trung vị +44%, p = 0.021
Khớp với kết quả công cụ distribution.py đã lưu.
```

(a) Khi so rời, kết quả của hai cấu hình trộn hai nguồn biến thiên: khác cấu hình **và** khác mô hình. Dải của chúng chồng lên nhau (R = 5 thấp nhất +108% nhưng R = 10 cao nhất +187%), nên còn 24% số cặp cho kết quả ngược. Khi so theo cặp, cùng một mô hình giữ cố định, phần biến thiên do mô hình bị triệt tiêu và chỉ còn tác động của cấu hình: R = 5 hơn ở 9/10 mô hình. Mô hình "may" (g8: 309% và 145%) giúp cả hai cấu hình, mô hình "xui" (g0, g6) kéo cả hai xuống.

(b) Nếu hai cấu hình thật ra ngang nhau, số mô hình mà A hơn B là nhị thức với n = 10, xác suất 1/2. Xác suất hai phía của "≥ 9 hoặc ≤ 1 trên 10" là 2 × (C(10,9) + C(10,10)) / 2<sup>10</sup> = 2 × 11 / 1024 = 22/1024 ≈ 0,0215, khớp với p = 0,021. Một phía là 11/1024 ≈ 0,0107. Lưu ý: p nhỏ chỉ nói rằng R = 5 hơn R = 10 **trên các mô hình này**; nó không loại được thiên lệch do R = 5 được chọn sau khi đã nhìn dữ liệu.

**Bài 14.2.** Thước đo gợi ý: **lợi nhuận vượt trội trung bình mỗi 10 phiên của 20% mã điểm cao nhất** (hoặc top 5), tính bằng lợi nhuận mã trừ trung bình mọi mã cùng ngày, rồi trung bình theo ngày. Nó phản ánh đúng thứ danh mục chỉ-mua đầu tư vào. Nhược điểm: (i) top 5 mỗi ngày quá ít nên rất nhiễu, top 20% ổn định hơn nhưng pha loãng; (ii) lợi nhuận 10 phiên của các ngày kề nhau chồng lấn nên t-stat phải tính trên mẫu cách nhau 10 phiên; (iii) nó chưa tính vòng quay và phí, nên vẫn cần chạy mô phỏng danh mục đầy đủ.

**Bài 14.3.** Báo cáo quý chỉ được biết sau ngày công bố, trung vị khoảng 30 ngày sau cuối quý. Nếu `ep` dùng lợi nhuận quý từ ngày kết thúc quý, mô hình "biết trước" một tháng thông tin khi giá chưa phản ứng, nên yếu tố trông tốt hơn thực tế. Rủi ro còn lại của việc dùng `publicDate` của bản đang lưu: nguồn có thể đã **cập nhật số liệu sau ngày công bố** (trong dữ liệu thật, `updateDate` của quý 1/2026 muộn hơn `publicDate` khoảng hai đến ba tuần; FPT: công bố 28/04, cập nhật 18/05). Khi đó con số lưu có thể là bản sửa, còn ngày vẫn là ngày công bố đầu. Lệch này nhỏ nhưng có thể là nhìn trước nhẹ; cách giảm là thêm độ trễ an toàn vài ngày hoặc lưu lịch sử các bản công bố.

**Bài 14.4.** Gợi ý kế hoạch, viết trước khi chạy:
- **Giả thuyết:** chỉ số cơ bản là tín hiệu chậm, nên mô hình được train cho nhãn 20 phiên và có thêm chín yếu tố cơ bản sẽ tốt hơn mô hình 20 phiên không có chúng.
- **Thước đo chính:** lợi nhuận vượt trội của top 20% mỗi 20 phiên (không phải RankIC cả tập), so theo cặp trên cùng 10 nhóm seed.
- **Tiêu chí đạt:** cao hơn ở ít nhất 7/10 nhóm, trung vị chênh lệch dương, và cao hơn ở ít nhất 4/6 năm ngoài mẫu.
- **Dữ liệu:** chỉ đến 30/10/2026; không dùng giai đoạn tiền ảo.
- **Số lần thử:** một phép so sánh mô hình; ghi vào tổng số lần thử.
- **Không được làm sau khi thấy kết quả:** đổi nhãn sang 15 hay 30 phiên, đổi tập yếu tố, nới ngưỡng 7/10, hoặc báo cáo riêng nhóm seed đẹp nhất. Mỗi thay đổi như vậy là một lần thử mới.

## Chương 15

**Bài 15.1.** Kết quả chạy `bt12_sql_rankic.py` (17/11/2026):

```output
Dữ liệu giả: SQL 7 ngày, pandas 7 ngày; chênh lệch lớn nhất 5.55e-17

Dữ liệu thật: 1 ngày đã có kết quả thật để tính RankIC
trade_date   model_version   n  rank_ic
2026-11-02 rank_2026-11-02 194 0.064596
```

`RANK()` gán cho mọi giá trị trùng **cùng hạng thấp nhất** của nhóm trùng; `pandas.rank()` mặc định gán **hạng trung bình**. Với 6 lợi nhuận bằng 0 ở đầu bảng, `RANK()` cho cả sáu hạng 1, còn hạng trung bình là 3,5. Hệ số tương quan tính trên hạng sai sẽ lệch, và lệch nhiều nhất khi có nhiều giá trị trùng, đúng tình huống của lợi nhuận bằng 0 (mã không giao dịch). Công thức `RANK() + (số giá trị trùng − 1) / 2` cho ra hạng trung bình, và nhờ đó SQL khớp pandas đến 5,55 × 10<sup>−17</sup>.

**Bài 15.2.** Đáp án (đã chạy thử trên `data/stock.db`, chỉ đọc):

```sql
WITH r AS (
  SELECT portfolio, date, positions,
         ROW_NUMBER() OVER (PARTITION BY portfolio ORDER BY date) AS rn_all,
         ROW_NUMBER() OVER (PARTITION BY portfolio, positions = 0 ORDER BY date) AS rn_kind
  FROM paper_equity),
islands AS (
  SELECT portfolio, positions = 0 AS empty, rn_all - rn_kind AS island,
         COUNT(*) AS sessions, MAX(date) AS last_date
  FROM r GROUP BY portfolio, empty, island)
SELECT portfolio, sessions AS empty_sessions
FROM islands i
WHERE empty = 1 AND last_date = (SELECT MAX(date) FROM paper_equity WHERE portfolio = i.portfolio);
```

```output
 portfolio  empty_sessions
  model_10              12
model_10_r5              12
```

`etf` không xuất hiện vì phiên cuối của nó không rỗng (nó có 1 phiên rỗng ở ngày đầu, nhưng đó không phải chuỗi đang diễn ra). Hai `ROW_NUMBER()` lệch nhau cho cùng một hiệu số trong một chuỗi liên tiếp cùng loại (rỗng hoặc không rỗng).

**Bài 15.3.** `fetch_prices` tải **tăng dần** và ghi đè phần chồng lấn 10 ngày, nên chạy lại cho cùng trạng thái cuối: **idempotent**, thử lại an toàn. `paper_trade` ghi sổ lệnh, cập nhật số dư và vị thế; nếu một lần thử dở dang rồi lần sau chạy lại, ta không chắc trạng thái lần trước. (Trong mã hiện tại giao dịch cơ sở dữ liệu chỉ ghi khi hoàn tất nên thực tế an toàn hơn vẻ ngoài, nhưng chính sách thận trọng là không tự thử lại, để con người nhìn nguyên nhân.) Điều kiện để thử lại an toàn: (i) cùng đầu vào cho cùng kết quả; (ii) không ghi dở (hoặc ghi toàn bộ hoặc không gì cả); (iii) không có tác dụng phụ ra ngoài (như gửi thông báo trùng).

**Bài 15.4.** Gợi ý quy trình:
1. Chạy Airflow trên **bản sao** vài ngày; mỗi ngày so `paper_equity` và `predictions` của bản sao với bản thật (phải khớp).
2. Chốt một ngày làm việc bình thường, sau khi lần chạy 15:30 của Task Scheduler hoàn tất.
3. **Tắt** tác vụ trong Task Scheduler. Kiểm tra bằng cách chạy tay một lần `Get-ScheduledTask`.
4. Trỏ `STOCK_STATE` về dự án thật, khởi động cụm, rồi **bật (unpause) DAG** (nhớ rằng nó chạy ngay một lần cho khung 15:30 gần nhất; nếu ngày đó đã xử lý xong thì `paper_trade` báo "không có phiên mới" và bỏ qua).
5. Điều kiện để tiến: lần chạy đầu thành công, `runs` có dòng mới, báo cáo được gửi. Điều kiện quay lại: lần chạy lỗi hoặc dashboard thiếu dòng `runs`.
6. **Quay lại:** tạm dừng DAG, bật lại Task Scheduler. Vì `live.daily` tự xử lý bù các phiên bị lỡ nên không mất phiên nào.
7. Sao lưu `data/stock.db` trước khi chuyển.

**Bài 15.5.** Chạy nghiên cứu **trong container** (ảnh dev cộng MLflow). Ưu: cách ly cả hệ điều hành, tái lập tốt, không có nguy cơ đổi thư viện của máy. Nhược: chậm hơn khi đọc 500 MB dữ liệu qua thư mục gắn từ Windows, ảnh lớn, nhiều bước hơn cho người mới. Môi trường ảo riêng nhẹ hơn và đủ cho mục đích ở đây; container đáng cân nhắc khi cần chạy giống hệt trên nhiều máy.

