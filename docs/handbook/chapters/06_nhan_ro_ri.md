# Chương 6. Nhãn, đặc trưng và rò rỉ dữ liệu

Mô hình học đúng thứ bạn dạy nó. Nếu nhãn thưởng cho điều không giao dịch được, mô hình sẽ học điều không giao dịch được. Nếu đặc trưng lén chứa tương lai, mô hình sẽ "dự báo" hoàn hảo trong backtest và vô dụng ngoài đời. Chương này là chương quan trọng nhất về kỹ thuật: phần lớn backtest đẹp bất thường trên đời hỏng ở đây.

## 6.1 Nhãn phải khớp với cách bạn giao dịch

Phiên bản đầu của dự án dùng nhãn: *"giá đóng cửa sau 5 phiên cao hơn giá đóng cửa hôm nay trên 2%"*. Nghe hợp lý, nhưng hôm nay bạn không mua được ở giá đóng cửa hôm nay: tín hiệu chỉ có sau khi phiên đóng cửa. Nhãn này thưởng cho cả phần **nhảy giá qua đêm** mà không ai bắt được.

Hệ quả đo được: trong những dòng có đột biến dòng tiền, tỷ lệ nhãn 1 là **39,5%**, so với 28,9% trên toàn bảng. Trông như một tín hiệu mạnh. Nhưng phần lớn chênh lệch đến từ cú nhảy giá sáng hôm sau, đúng thứ người mua đuổi phải trả (Chương 5).

:::du-an
`add_label` trong `src/features/build.py` sau khi sửa:

```python
def add_label(df, horizon, threshold):
    # Tín hiệu ngày t chỉ mua được ở giá mở cửa t+1, bán ở giá mở cửa sau horizon phiên.
    fwd = df["open"].shift(-(horizon + 1)) / df["open"].shift(-1) - 1
    df["label"] = (fwd > threshold).astype("float64").where(fwd.notna())
    return df
```

Với nhãn mới, tỷ lệ nhãn 1 trên toàn bảng là 29,9%. Dữ liệu nghiên cứu dùng cùng định nghĩa cho lợi nhuận tương lai `fwd_ret_5/10/20` (mở cửa t+1 → mở cửa t+1+h, hàm `forward_returns` trong `src/backtest/screener.py`).
:::

## 6.2 Phân loại, hồi quy hay xếp hạng?

| Kiểu nhãn | Ví dụ | Ưu điểm | Nhược điểm |
|---|---|---|---|
| Phân loại | 1 nếu tăng > 2% trong 10 phiên | Dễ hiểu, ra xác suất | Ngưỡng tuỳ ý; tỷ lệ nhãn 1 dao động theo thị trường chung |
| Hồi quy | Lợi nhuận 10 phiên | Giữ đủ thông tin độ lớn | Vài mã tăng 40% chi phối hàm mất mát |
| **Xếp hạng** | Thứ hạng phần trăm của lợi nhuận **trong ngày** | Loại phần chung của thị trường; bền với ngoại lai; đúng với việc chọn top k | Mất thông tin "thị trường lên hay xuống", phải xử lý bằng lớp riêng |

Nhãn xếp hạng trong dự án giống `CSRankNorm` của Qlib: mỗi ngày, xếp lợi nhuận tương lai của mọi mã từ thấp đến cao rồi đổi thành phần trăm trong khoảng (0, 1].

```python
def rank_label(data, ret):
    return data.groupby("date")[ret].rank(pct=True)       # src/research/model.py
```

Một ngày thị trường giảm 5% và một ngày thị trường tăng 5% cho ra **cùng một phân phối nhãn**. Mô hình buộc phải học sự khác biệt giữa các mã, không thể "ăn gian" bằng cách đoán xu hướng chung.

## 6.3 Đặc trưng: bốn quy tắc thiết kế

Bảng đặc trưng có 22 cột, chia nhóm:

| Nhóm | Đặc trưng |
|---|---|
| Lợi suất | `ret_1`, `ret_5`, `ret_20`, `rel_ret_5` (so với VN-Index) |
| Xu hướng | `close_ma20`, `close_ma50`, `ma20_ma50` |
| Động lượng | `rsi14`, `macd_hist` (chia cho giá) |
| Rủi ro | `volatility20` |
| Khối lượng, dòng tiền | `volume_ratio20`, `value_ratio20`, `value_ratio60`, `avg_value20` |
| Đột phá | `breakout20`, `breakout250` |
| Trần/sàn | `limit_up_streak`, `limit_down_streak`, `gap` |
| Tuổi niêm yết | `listed_sessions` (tối đa 250) |
| Thị trường | `index_close_ma50`, `breadth_ma20` (tỷ lệ mã trên MA20) |

Bốn quy tắc:

1. **Chỉ dùng quá khứ.** Mọi cửa sổ trượt nhìn về phía sau. RSI dùng `ewm(adjust=False)`, tức đệ quy từ đầu chuỗi, nên không nhìn về tương lai.
2. **Không phụ thuộc mức giá.** Giá giữa các mã chênh nhau hơn 10 lần, nên dùng tỷ lệ và phần trăm. Ví dụ `macd_hist` được chia cho giá đóng cửa, vì MACD thô của mã giá 100.000 lớn gấp 10 lần mã giá 10.000 dù hình dạng như nhau.
3. **So với mốc không chứa hôm nay.** `value_ratio20` = giá trị hôm nay / trung bình 20 phiên **trước** hôm nay. Nếu mốc chứa cả hôm nay, đột biến tự kéo mốc lên và làm yếu chính nó.
4. **Tính trên chuỗi đã điền phiên** (Chương 4), để "20 phiên" luôn là 20 phiên thật.

## 6.4 Rò rỉ dữ liệu: các kiểu thường gặp

Rò rỉ dữ liệu (data leakage) là khi mô hình được tiếp cận thông tin mà vào thời điểm ra quyết định nó **không thể có**.

| Kiểu | Ví dụ | Dấu hiệu | Phòng ngừa trong dự án |
|---|---|---|---|
| Đặc trưng nhìn tương lai | `rolling(center=True)`, `shift(-1)`, `bfill()`, chuẩn hoá bằng trung bình cả giai đoạn | Tương quan với lợi nhuận tương lai lớn bất thường | Phép thử cắt dữ liệu cho **mọi** đặc trưng |
| Nhãn lọt vào đặc trưng | Cột lợi nhuận tương lai trùng tên với đặc trưng | AUC gần 1, IC gần 1 | Tiền tố `fwd_ret_*`, `assert` chặn trùng tên |
| Train và test chồng lấn theo thời gian | Nhãn 10 phiên của ngày cuối tập train dùng giá trong tập test | Kết quả test tốt hơn hẳn tiền ảo | Khoảng đệm h + 1 phiên (Chương 7) |
| Tập mã dùng thông tin tương lai | Lọc bằng trạng thái hôm nay; chỉ mã còn niêm yết | Backtest tốt hơn tiền ảo một cách hệ thống | Lọc thanh khoản theo thời điểm; ghi rõ sai lệch sống sót |
| Chọn bằng dữ liệu kiểm tra | Chọn yếu tố, tham số sau khi nhìn ngoài mẫu | Kết quả ngoài mẫu "đẹp" sau nhiều lần sửa | Tiêu chí viết trước; khai báo họ cấu hình trước khi kiểm tra độ bền |

## 6.5 Phép thử cắt dữ liệu

Ý tưởng rất đơn giản và bắt được phần lớn rò rỉ ở đặc trưng: **giá trị đặc trưng tại ngày t tính trên dữ liệu đến t phải bằng giá trị tại ngày t tính trên toàn bộ dữ liệu.** Nếu thêm dữ liệu tương lai mà giá trị quá khứ thay đổi, đặc trưng đang nhìn tương lai.

```python
def leaks(fn, close, n_cuts=8):
    full = fn(close)                                      # tính trên toàn bộ dữ liệu
    for t in close.index[250::(len(close) - 250) // n_cuts]:
        if not np.isclose(fn(close[:t]).iloc[-1], full[t], equal_nan=True):
            return True                                   # giá trị tại t đổi khi có thêm tương lai
    return False
```

Kết quả thật trên FPT (Bài 6.3): đặc trưng đúng (giá so với MA20 quá khứ) có tương quan Spearman với lợi nhuận 10 phiên tới là **+0,001**, tức không có gì. Đặc trưng lỗi chỉ khác một tham số `center=True` có tương quan **−0,536**, đủ để "dự báo" thị trường tốt hơn mọi quỹ trên thế giới. Phép thử cắt dữ liệu bắt được nó ngay.

:::du-an
`tests/test_features.py` chạy phép thử cắt dữ liệu cho **mọi** đặc trưng, tại nhiều ngày cắt, với hai mã: một mã thiếu phiên và một mã niêm yết muộn. Khi viết test, dự án đã **cố ý cài rò rỉ giả** vào `breadth_ma20` và `value_ratio20` để chắc rằng test bắt được, rồi mới gỡ ra. Một test chưa từng thấy thất bại thì chưa chứng minh được gì.
:::

## 6.6 Sự cố AUC = 1,000

:::loi AUC bằng 1,000 ở lần chạy đầu của thí nghiệm Giai đoạn 3
**Triệu chứng.** Lần chạy đầu của thí nghiệm tổ hợp (`src/models/experiment.py`) cho AUC = 1,000: mô hình phân loại đúng tuyệt đối. Trong tài chính, AUC trên 0,6 đã đáng nghi; 1,000 chắc chắn là lỗi.

**Nguyên nhân gốc.** Cột lợi nhuận **tương lai** dùng để đánh giá được lưu với tên `ret_5` và `ret_20`, trùng tên với hai đặc trưng lợi nhuận **quá khứ**. Khi ghép bảng, cột tương lai ghi đè lên đặc trưng. Mô hình được cho xem đáp án.

**Cách sửa.**
1. Đổi tên mọi cột tương lai thành `fwd_ret_*`.
2. Trước khi thêm cột tương lai, kiểm tra tên có trùng cột đã có không; trùng thì báo lỗi `ValueError` ngay.
3. Thêm `tests/test_experiment.py`: sau bước chuẩn bị dữ liệu, mọi đặc trưng phải giữ nguyên giá trị gốc, và tương quan giữa `ret_5` (quá khứ) với `fwd_ret_5` (tương lai) phải nhỏ (dưới 0,5).

**Bài học.** Đặt tên là một phần của an toàn. Cột tương lai phải có tên "trông nguy hiểm" và khác hẳn cột quá khứ. Kết quả tốt bất thường là **triệu chứng của lỗi** cho đến khi chứng minh ngược lại.
:::

:::loi Cờ đột biến trùng tên đặc trưng
Các cờ của bộ lọc (ví dụ cờ "vượt đỉnh 20 phiên") ban đầu được đặt tên trùng với đặc trưng đã có (`breakout20` là một số thực: giá so với đỉnh 20 phiên). Hai cột khác nghĩa mà cùng tên thì khi ghép bảng, cột này đè lên cột kia. Cách sửa: đổi tên cờ thành `new_high20`, `new_high250`. Cùng một bài học với sự cố AUC: **không để hai khái niệm khác nhau dùng chung một tên**.
:::

:::phong-van
"Bạn phát hiện rò rỉ dữ liệu bằng cách nào?" Trả lời theo ba lớp:
1. **Phòng ngừa trong thiết kế:** cửa sổ chỉ nhìn quá khứ, đặt tên tách bạch, khoảng đệm giữa train và test.
2. **Kiểm tra tự động:** phép thử cắt dữ liệu cho từng đặc trưng; test cố ý cài rò rỉ để chứng minh phép thử hoạt động.
3. **Nghi ngờ kết quả:** AUC hay IC cao bất thường, Sharpe trên 2, kết quả test tốt hơn hẳn tiền ảo thì dừng lại tìm lỗi trước khi vui mừng.

Kể sự cố AUC = 1,000 như một ví dụ thật sẽ thuyết phục hơn mọi định nghĩa.
:::

## 6.7 Bài tập chương 6

:::bai-tap
**Bài 6.1.** Giải thích bằng cơ chế vì sao nhãn "đóng cửa t → đóng cửa t+5" làm tỷ lệ nhãn 1 của các dòng có đột biến cao hơn hẳn (39,5% so với 28,9%), và vì sao nhãn "mở cửa t+1 → mở cửa t+6" xoá được ảo ảnh đó.

**Bài 6.2.** Tìm mọi chỗ rò rỉ trong đoạn code sau:

```python
df["ma20"] = df["close"].rolling(20, center=True).mean()
df["z_vol"] = (df["volume"] - df["volume"].mean()) / df["volume"].std()
df["close_filled"] = df["close"].bfill()
df["target"] = df["close"].shift(5) / df["close"] - 1      # lợi nhuận 5 phiên TỚI?
df = df.dropna()
```

**Bài 6.3 [code].** Chạy `bt06_ro_ri.py`. Thêm một đặc trưng thứ ba là z-score của giá trên **toàn bộ** chuỗi (`(c - c.mean()) / c.std()`). Phép thử cắt dữ liệu có bắt được không? Tương quan với lợi nhuận tương lai ra sao?

**Bài 6.4.** Nhãn 10 phiên của ngày t dùng giá mở cửa t+1 và t+11. Vì sao khoảng đệm giữa tập train và tập test phải là h + 1 = 11 phiên chứ không phải 10?

**Bài 6.5.** Vì sao không dùng k-fold cross-validation có xáo trộn ngẫu nhiên cho dữ liệu chuỗi thời gian tài chính? Nêu ít nhất hai cơ chế rò rỉ.
:::
