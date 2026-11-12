# Chương 7. Backtest đúng cách

Backtest là mô phỏng: "nếu tôi đã giao dịch theo quy tắc này trong quá khứ, kết quả sẽ ra sao". Nó là công cụ mạnh nhất để **bác bỏ** một ý tưởng, và là công cụ nguy hiểm nhất khi dùng để **tối ưu** một ý tưởng. Chương này mô tả cách StockAssistant mô phỏng, cách nó chia dữ liệu, và các phép kiểm tra độ bền mà một kết quả phải qua.

## 7.1 Vì sao backtest hay nói dối

- **Chỉ có một quá khứ.** Lợi nhuận 2018–2026 là một con đường trong vô số con đường có thể đã xảy ra. Một cấu hình khớp tốt con đường đó chưa chắc khớp con đường tiếp theo.
- **Mỗi lần thử là một lần "hỏi" dữ liệu.** Hỏi đủ nhiều thì dữ liệu sẽ trả lời điều bạn muốn nghe (Chương 3, đa kiểm định).
- **Chi phí và khả năng khớp lệnh luôn bị đánh giá thấp**, vì chúng là phần khó mô phỏng nhất.
- **Lỗi lập trình nhỏ** (lệch một phiên, rò rỉ một cột) cho kết quả đẹp hơn chứ hiếm khi xấu hơn. Ta tìm lỗi khi kết quả xấu, nhưng hiếm khi tìm lỗi khi kết quả đẹp.

Vì vậy, mục tiêu của backtest trong dự án là **trả lời câu hỏi "có lợi thế không" một cách khó tính nhất có thể**, không phải tìm cấu hình lãi nhiều nhất.

## 7.2 Mô phỏng như thật: luật của `simulate_topk`

| Luật | Cài đặt | Vì sao |
|---|---|---|
| Thời điểm | Điểm tính sau phiên t, lệnh khớp ở giá **mở cửa t+1** | Không ai mua được ở giá đóng cửa của chính ngày tạo tín hiệu |
| Khả năng khớp | Chỉ khớp khi phiên có giá và khối lượng > 0 | Mã không giao dịch thì không mua bán được |
| Trần/sàn khoá | Không mua khi trần cả phiên; không bán khi sàn cả phiên, dời sang phiên sau | Chương 2 |
| T+2 | Chỉ bán khi đã giữ ≥ 2 phiên | Thanh toán T+2 |
| Số lượng | `cổ phiếu = ⌊ngân sách / (giá × (1 + phí + trượt giá lô lẻ))⌋`, có thể làm tròn lô 100 | Chừa tiền phí; mô phỏng lô chẵn |
| Chi phí | Phí mua; phí bán + thuế bán; trượt giá cho phần lô lẻ | Chương 2 |
| Tỷ trọng | Mỗi lần xét lại, mục tiêu mỗi mã = giá trị danh mục / k | Chia đều |
| Dự phòng | Mua lần lượt theo thứ hạng, xét tối đa 3 × số chỗ trống | Nếu mã đầu bảng không khớp được thì lấy mã tiếp theo |
| Định giá | Giá trị danh mục theo giá đóng cửa (điền tiếp nếu mã không giao dịch) | Đánh dấu theo thị trường mỗi phiên |
| Lớp rủi ro | Tín hiệu thị trường xấu: bán hết, không mua | Chương 9 |

:::du-an
Trích đoạn cốt lõi của phần bán trong `src/research/portfolio.py`:

```python
floor_locked = panel.high[i, j] <= panel.prev_close[i, j] * (1 - LIMIT_HIT)
if tradable(i, j) and not floor_locked and i - h["entry_i"] >= min_hold:
    px = panel.open[i, j]                       # bán ở giá mở cửa
    gross = h["shares"] * px * PRICE_UNIT
    rate = sell_cost + odd_rate(h["shares"])    # phí + thuế + trượt giá phần lô lẻ
    cash += gross * (1 - rate)
else:
    stuck += 1                                  # không bán được, thử lại phiên sau
```

`Panel` (`src/backtest/screener.py`) xếp dữ liệu mọi mã thành ma trận ngày × mã, nên mỗi phiên chỉ là tra mảng. Nhờ vậy một cấu hình 5,6 năm chạy chưa tới một giây, đủ nhanh để thử hàng trăm cấu hình và hàng nghìn danh mục ngẫu nhiên.
:::

Mô phỏng vẫn còn những chỗ **lạc quan** đã biết, cần nhớ khi đọc kết quả:
- bán ở giá mở cửa T+2, trong khi thực tế chỉ bán được từ phiên chiều T+2 (Chương 2);
- coi như khớp toàn bộ khối lượng ở giá mở cửa, không có tác động giá (hợp lý với lệnh vài triệu đồng, sai với lệnh vài tỷ);
- trượt giá lô lẻ là một hằng số đoán trước, chưa đo thật;
- sai lệch sống sót (Chương 4).

## 7.3 Walk-forward: train quá khứ, kiểm tra tương lai, cuốn chiếu

Một mô hình đánh giá trên dữ liệu nó đã học thì luôn đẹp. Cách đúng là **walk-forward**: train trên một cửa sổ quá khứ, dự báo khoảng ngay sau đó, rồi trượt cửa sổ lên và lặp lại. Gom các khoảng dự báo lại, ta có một chuỗi điểm **hoàn toàn ngoài mẫu** dài 5,6 năm.

{{fig:walk_forward|<b>Hình 7.1.</b> 12 fold walk-forward thật của mô hình xếp hạng (Bài 7.1): train 3 năm, test 6 tháng, trượt 6 tháng. Giữa train và test có khoảng đệm 11 phiên (nhãn 10 phiên + 1), để nhãn của những ngày cuối tập train không dùng giá trong tập test.}}

Ba chi tiết dễ sai:

1. **Khoảng đệm (gap, còn gọi là purging/embargo).** Nhãn của ngày t dùng giá đến phiên t + 1 + h. Nếu ngày cuối tập train sát ngày đầu tập test, nhãn train "biết" giá của tập test. Hàm `walk_forward_splits` bỏ h + 1 phiên cuối của tập train.
2. **Dừng sớm cũng cần dữ liệu kiểm định theo thời gian.** LightGBM dừng sớm dựa trên 20% **cuối** của tập train (`VALID_SHARE = 0.2`), cũng có khoảng đệm, không lấy ngẫu nhiên.
3. **Cửa sổ trượt hay cửa sổ mở rộng.** Dự án dùng cửa sổ trượt 3 năm: mô hình quên dần thị trường xa, thích nghi nhanh hơn, đổi lại có ít dữ liệu hơn. Cửa sổ mở rộng (dùng toàn bộ quá khứ) là phương án đáng thử.

:::du-an
```python
def walk_forward_splits(dates, train_years, test_months, step_months, gap=0):   # src/models/train.py
    sessions = pd.DatetimeIndex(dates.unique()).sort_values()
    test_start = sessions[0] + pd.DateOffset(years=train_years)
    while test_start <= sessions[-1]:
        test_end = test_start + pd.DateOffset(months=test_months)
        train_sessions = sessions[(sessions >= test_start - pd.DateOffset(years=train_years))
                                  & (sessions < test_start)]
        if gap:
            train_sessions = train_sessions[:-gap]          # khoảng đệm
        yield (dates.index[dates.isin(train_sessions)],
               dates.index[(dates >= test_start) & (dates < test_end)])
        test_start += pd.DateOffset(months=step_months)
```
:::

## 7.4 Trong mẫu, ngoài mẫu và khai báo trước

| Giai đoạn | Thời gian | Được dùng để |
|---|---|---|
| Trong mẫu | 2018-03 → 2021-03 | Chọn yếu tố, chọn tham số, thiết kế |
| Ngoài mẫu | 2021-03 → 2026-11 | **Chỉ** đánh giá; mọi so sánh cuối cùng dựa trên giai đoạn này |
| Tiền ảo | từ 2026-11 | Kiểm tra trên dữ liệu chưa ai nhìn thấy |

Giai đoạn ngoài mẫu chỉ có giá trị khi bạn **không quay lại sửa** sau khi nhìn. Dự án dùng hai kỹ thuật:

- **Viết kế hoạch trước khi chạy.** `docs/RESEARCH_PLAN.md` ghi tiêu chí chọn yếu tố, lưới tham số và tiêu chí "hiệu quả" trước khi có kết quả.
- **Khai báo họ cấu hình trước khi kiểm tra độ bền.** Họ `model_10`, gồm k ∈ {5, 10}, R ∈ {10, 20}, đệm 2 và 3 lớp rủi ro (12 cấu hình), được khai báo trước. Kiểm tra độ bền chạy trên cả họ, không chỉ trên cấu hình đẹp nhất.

## 7.5 Mốc so sánh

| Mốc (ngoài mẫu 2021-03-22 → 2026-11-02) | Tổng | MaxDD |
|---|---|---|
| VN30 mua giữ | +51,3% | 42,5% |
| ETF FUEKIV30 mua giữ (từ 2022-01) | +26,9% | 41,3% |
| Đều trọng số toàn tập mã, không phí (tham khảo) | +24,5% | 58,8% |
| Danh mục ngẫu nhiên cùng cấu hình | 5 lần chạy cho mỗi cấu hình trong lưới; 30 lần khi kiểm tra độ bền | |

## 7.6 Kiểm tra độ bền

Một kết quả chỉ đáng tin nếu nó **không phụ thuộc vào những lựa chọn tuỳ ý**. Ví dụ đáng nhớ nhất của dự án: thí nghiệm tốt nhất Giai đoạn 3 (mua 1 mã mỗi ngày theo mô hình phân loại, giữ 20 phiên) lãi +86,5%. Chỉ đổi seed ngẫu nhiên của LightGBM:

{{fig:seeds|<b>Hình 7.2.</b> Cùng dữ liệu, cùng đặc trưng, cùng tham số; chỉ khác seed. Khoảng 70 lệnh của một danh mục một mã là quá ít để phân biệt kỹ năng với may mắn.}}

Các phép kiểm tra độ bền áp cho họ `model_10` (vốn 2 triệu, lô lẻ):

| Kiểm tra | Kết quả |
|---|---|
| Đổi seed (1–3 → 4–6) | Thắng VN30: 11/12 → **8/12** cấu hình |
| So với 30 danh mục ngẫu nhiên | Thắng 80–100% ở mọi cấu hình |
| Trượt giá lô lẻ 0% | +40% đến +181% |
| **Trượt giá lô lẻ 0,5%** | **Chỉ 1–2/12 cấu hình còn thắng VN30**; có cấu hình lỗ |
| Chỉ lô chẵn | k = 10 gần như không mua được (≈ 0%); k = 5 từ +7% đến +170% |
| Từng năm | Chỉ thắng VN30 ở 2–3/6 năm; phần thắng tập trung vào 2021–2022 |
| MaxDD | 21–33% khi có lớp rủi ro; 52–62% khi không |

Ngoài ra còn các phép kiểm tra rẻ mà nên làm với mọi chiến lược: **phí gấp đôi**, **bỏ 2 lệnh lãi lớn nhất** (Giai đoạn 2.5: quy tắc A từ −63% xuống −88,8%), **trễ một phiên** (khớp ở mở cửa t+2 thay vì t+1).

## 7.7 Tiêu chí "hiệu quả"

Một cấu hình được coi là hiệu quả khi, **ngoài mẫu**:
1. thắng VN30 và ETF mua giữ sau phí;
2. thắng ít nhất 80% danh mục ngẫu nhiên cùng cấu hình;
3. Deflated Sharpe ≥ 0,95 sau khi tính đủ số lần thử;
4. vẫn dương khi trượt giá lô lẻ 0,5%;
5. không phụ thuộc vào 1–2 năm đặc biệt.

Kết quả: **không cấu hình nào trong 270 cấu hình đạt đủ.** Rào cản chính là Deflated Sharpe (cao nhất 0,46). Đây không phải thất bại của dự án, mà là thành công của quy trình: nó ngăn bạn dùng tiền thật cho một lợi thế chưa đủ chắc.

## 7.8 Kiểm thử chính bộ mô phỏng

Bộ mô phỏng cũng là code, cũng có lỗi. Dự án kiểm thử nó theo ba cách:

- **Tính tay:** bộ mô phỏng một mã của Giai đoạn 2 được đối chiếu với kết quả tính tay (mua giữ khớp 6 chữ số); vào lệnh đúng giá mở cửa phiên sau và tính đủ phí (`test_enters_next_open_and_charges_costs` trong `tests/test_backtest.py`).
- **Bất biến trên dữ liệu ngẫu nhiên:** `test_simulate_invariants_random` chạy nhiều seed; không có tín hiệu thì không giao dịch (`test_no_signal_no_trades`).
- **Hai cài đặt độc lập phải khớp nhau:** sổ lệnh ảo `Book` (chạy từng phiên, lưu/nạp trạng thái) và `simulate_topk` (chạy một lượt) phải cho **cùng giá trị danh mục từng phiên**, sai số 10<sup>−12</sup> (`tests/test_paper.py`). Dữ liệu giả trong test cố ý có phiên trần/sàn khoá, phiên khối lượng 0 và phiên bị mất, vì dữ liệu test quá "sạch" sẽ không bắt được lỗi ở những trường hợp đó.

:::bai-hoc
Khi hai cách tính độc lập cho cùng một kết quả, bạn có bằng chứng mạnh rằng cả hai đều đúng. Kỹ thuật này rẻ và hiệu quả hơn nhiều so với việc đọc đi đọc lại một cài đặt.
:::

:::phong-van
"Mô tả cách bạn backtest một chiến lược." Một câu trả lời có cấu trúc:
1. dữ liệu đúng thời điểm và cách xử lý sai lệch sống sót;
2. luật khớp lệnh (giá nào, khi nào, trần/sàn, T+2, lô);
3. chi phí và trượt giá;
4. walk-forward có khoảng đệm;
5. mốc so sánh (mua giữ, ngẫu nhiên);
6. kiểm tra độ bền và điều chỉnh đa kiểm định;
7. những giả định còn lạc quan.

Nói được mục 7 cho thấy bạn hiểu giới hạn của chính mình. Người phỏng vấn đánh giá cao điều đó.
:::

## 7.9 Bài tập chương 7

:::bai-tap
**Bài 7.1 [code].** Chạy `bt07_walk_forward.py`. Có bao nhiêu fold? Vì sao fold cuối chỉ có khoảng 6.800 dòng test? Nhãn 10 phiên của những ngày cuối fold đó có đủ không?

**Bài 7.2.** Liệt kê mọi luật trong `simulate_topk` làm mô phỏng "giống thật". Chỉ ra thêm ít nhất hai giả định vẫn còn lạc quan ngoài những giả định đã nêu ở mục 7.2.

**Bài 7.3.** Thiết kế một phép kiểm tra độ bền mới, ví dụ khớp ở giá trung bình (mở + cao + thấp + đóng) / 4 thay vì giá mở cửa, hoặc trễ một phiên. Viết trước kết quả nào sẽ khiến bạn bỏ chiến lược.

**Bài 7.4.** Vì sao danh mục 1 mã (Giai đoạn 3) dao động theo seed mạnh hơn nhiều so với danh mục 5 mã? Liên hệ với số "lần đặt cược độc lập".

**Bài 7.5.** Đọc `test_book_matches_research_simulator` trong `tests/test_paper.py`. Vì sao test cố ý lưu rồi nạp lại trạng thái `Book` giữa chừng (`if i % 7 == 3`)? Lỗi nào ngoài đời thật mà dòng này bảo vệ?
:::
