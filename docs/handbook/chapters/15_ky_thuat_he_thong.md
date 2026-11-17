# Chương 15. Từ script đến hệ thống: kỹ thuật phần mềm và dữ liệu

Các chương trước nói về **nghiên cứu đúng**. Chương này nói về **vận hành đúng**: làm cho một dự án nghiên cứu có thể kiểm tra tự động, chạy lại ở máy khác, điều phối từng bước và theo dõi lịch sử thí nghiệm. Đây là phần giao nhau giữa nghiên cứu định lượng và công việc kỹ sư dữ liệu, và là phần mà các vị trí kỹ sư kiểm tra nhiều nhất.

Có một ràng buộc xuyên suốt: mọi thứ trong chương này được thêm vào **khi phép thử tiền ảo 3 tháng đang chạy**, nên không được đụng vào nó. Mục 15.8 nói cách làm điều đó.

## 15.1 Chất lượng mã: `pyproject.toml`, ruff, mypy

Trước giai đoạn này dự án không có cấu hình đóng gói, không có kiểm tra kiểu, không có lint. File `pyproject.toml` gom ba cấu hình vào một nơi: pytest, ruff (kiểm tra kiểu viết mã) và mypy (kiểm tra kiểu dữ liệu).

- **ruff** chọn các nhóm lỗi `E, F, W, B, UP, I`. Lần đo đầu có 83 lỗi, đa số là dòng dài và `zip` thiếu `strict`; hai nhóm này bị bỏ qua có chủ đích vì mã dùng nhiều chú thích căn hàng. Không dùng `ruff format`, vì nó muốn viết lại 67 file và làm lịch sử git khó đọc. Kết quả: 0 lỗi.
- **mypy** ban đầu có 109 lỗi. Thay vì ép cả dự án sạch ngay, áp dụng **nâng dần**: nhóm hạ tầng (`utils`, `config`, `storage`, `notify`, một phần `paper`) phải sạch hoàn toàn; các module nghiên cứu còn nợ được liệt kê trong `pyproject.toml` và gỡ khỏi danh sách khi sửa xong.
- Sửa có chủ đích thay vì sửa hàng loạt. Ví dụ `get_env` được khai báo hai dạng (`overload`): có giá trị mặc định thì chắc chắn trả về chuỗi, không có thì có thể là `None`. Một biến môi trường thiếu giờ gây lỗi rõ ràng ở chỗ dùng, thay vì lỗi khó hiểu về sau.

:::luu-y
Sửa kiểu trong module nằm trên đường chạy thật (như `src/paper/engine.py`) phải đi kèm bằng chứng hành vi không đổi. Ở đây đó là test `test_paper.py`, đối chiếu sổ lệnh ảo với bộ mô phỏng nghiên cứu đến sai số 10<sup>−12</sup>.
:::

## 15.2 Tích hợp liên tục (CI)

File `.github/workflows/ci.yml` chạy `ruff`, `mypy` và `pytest` mỗi lần đẩy code lên nhánh chính hoặc mở pull request, thêm một job chỉ build ảnh Docker để bắt lỗi `Dockerfile`.

Điều quan trọng nhất của CI không nằm trong file cấu hình mà ở chỗ **test phải chạy được trên máy sạch**. Để kiểm chứng, bộ 201 test (lúc đó) được chạy trên một bản sao chỉ gồm mã nguồn, không có `data/`; tất cả đạt. Đó chính là lý do test của dự án dùng dữ liệu tổng hợp.

:::luu-y
Workflow này chưa được chạy trên GitHub thật; mới kiểm tra cú pháp và việc giải quyết phụ thuộc. Lần đẩy code đầu tiên, hãy xem tab Actions. Biết giới hạn của điều mình đã kiểm chứng cũng là một kỹ năng.
:::

## 15.3 SQL nâng cao trên dữ liệu thật

Dữ liệu của dự án nằm trong SQLite (`runs`, `predictions`, `paper_equity`, `paper_fills`). Ba truy vấn trong `src/storage/sql/` đều làm việc mà trước đó pandas đang làm, và mỗi truy vấn dạy một kỹ thuật:

| Truy vấn | Kỹ thuật SQL | Điểm cần để ý |
|---|---|---|
| `live_ic.sql` | Hàm cửa sổ `RANK() OVER (PARTITION BY ...)`, CTE nối tiếp | SQLite không có hàm tương quan nên tính Pearson trên các hạng; hạng trung bình khi có giá trị trùng giống `pandas.rank()` |
| `equity_weekly.sql` | Gom theo tuần, `LAG()`, `MAX() OVER (ROWS UNBOUNDED PRECEDING)` | Đỉnh chạy cho sụt giảm từng ngày; tuần bắt đầu từ thứ Hai |
| `run_streaks.sql` | "Gaps and islands": hiệu hai `ROW_NUMBER()` | Tìm chuỗi lần chạy lỗi liên tiếp |

Bằng chứng truy vấn đúng là **test đối chiếu với pandas**: trên dữ liệu giả có giá trị trùng, ngày thiếu mã và ngày suy biến (mọi giá trị bằng nhau), SQL và pandas phải cho cùng kết quả. Trên dữ liệu thật, số RankIC thực tế đầu tiên của tiền ảo chính là kết quả của `live_ic.sql`.

## 15.4 Docker

`Dockerfile` có hai target. `runtime` để chạy: ảnh Python slim, thư viện cài theo `requirements.lock` (ràng buộc bằng `-c`), người dùng thường `uid=1000`. `dev` thêm công cụ kiểm tra. `docker-compose.yml` định nghĩa bốn dịch vụ: `pipeline`, `status`, `dashboard`, `check`.

Các lựa chọn bảo mật, mỗi lựa chọn trả lời một câu hỏi "nếu mã bị khai thác thì sao":

| Lựa chọn | Mục đích |
|---|---|
| Người dùng thường, `cap_drop: ALL`, `no-new-privileges` | Không có đặc quyền trong container |
| Cổng chỉ mở trên `127.0.0.1` | Dashboard không ra mạng |
| Dữ liệu gắn `:ro` cho dashboard, hệ thống tệp chỉ đọc | Dashboard không ghi được |
| `.dockerignore` chặn `.env`, dữ liệu, mô hình | Ảnh không chứa bí mật; đã kiểm tra bằng cách tìm `.env`, `.db`, `.pkl` trong ảnh |

Kiểm chứng: 208 test, `ruff` và `mypy` đạt **bên trong container Linux** (đồng thời là bằng chứng mã không phụ thuộc Windows); lệnh `status` trong container cho số liệu giống hệt bản chạy trên máy, với dữ liệu gắn chế độ chỉ đọc.

## 15.5 Điều phối bằng Airflow

Airflow cho một pipeline những thứ mà một script không có: thử lại từng bước, thấy bước nào chậm hay hỏng, bỏ qua phần sau theo điều kiện, lịch sử chạy có giao diện. Nhưng nó chỉ điều phối được thứ **đã được tách thành bước**. `daily_run.py` làm tất cả trong một hàm, nên việc đầu tiên là tách.

{{fig:dag|<b>Hình 15.1.</b> DAG <code>stock_daily</code>. Mười task theo thứ tự; <code>paper_trade</code> chạy ba task sau nó song song; <code>finish</code> luôn chạy cuối cùng, kể cả khi bước trước lỗi hay bị bỏ qua.}}

Các quyết định thiết kế chính:

1. **Mỗi bước là một lệnh Python** (`python -m src.pipeline.steps <bước>`), dùng chung các hàm gốc với `daily_run.py`. Bước độc lập chạy và test được ngoài Airflow.
2. **Trạng thái giữa các bước** (danh sách mã lỗi, báo cáo, mã lần chạy) lưu vào một file JSON nhỏ, khoá theo `run_id`. Airflow không cần biết về dữ liệu.
3. **Mã thoát 99 nghĩa là "không cần làm tiếp"**. `skip_on_exit_code=99` đánh dấu task `skipped` và các task sau bị bỏ qua. Đây là cách xử lý cuối tuần và ngày nghỉ.
4. **`finish` dùng `trigger_rule="all_done"`**: ghi kết quả vào bảng `runs` (để dashboard và cảnh báo sức khoẻ vẫn hoạt động) và gửi thông báo khi lỗi, bất kể bước trước ra sao.
5. **`paper_trade` không tự thử lại** (`retries=0`) vì nó ghi sổ lệnh. `fetch_prices` thử lại 2 lần vì tải tăng dần nên lặp lại an toàn. Đây là tính chất **idempotent** quyết định chính sách thử lại.
6. **Thư viện của dự án nằm trong một môi trường ảo riêng bên trong ảnh Airflow**, không cài chung. Airflow ghim phiên bản thư viện riêng và hai bên hay xung đột; môi trường riêng cũng tránh việc Airflow nạp pandas và LightGBM mỗi lần quét file DAG.
7. **Khoá chạy chung.** Airflow và `daily_run.py` dùng cùng cơ chế "running" trong bảng `runs`, nên lỡ chạy cùng lúc thì bên sau tự bỏ qua.

| | Task Scheduler + `daily_run.py` | Airflow |
|---|---|---|
| Thành phần | Một tiến trình Python | API server, scheduler, dag-processor, Postgres |
| Thử lại từng bước | Không | Có |
| Quan sát | Log và bảng `runs` | Giao diện web theo từng task |
| Khi máy ngủ lúc 15:30 | Chạy bù khi máy bật | Phụ thuộc Docker Desktop đang chạy |
| Chi phí vận hành | Rất thấp | Vài GB bộ nhớ, nhiều thứ có thể hỏng |
| Vai trò hiện tại | **Chạy thật** | Đã xây và thử trên bản sao; đang tắt |

Lần thử chạy trên **bản sao dữ liệu** kiểm cả hai đường: đường "không có phiên mới" (task sau bị bỏ qua đúng thiết kế) và đường thành công đầy đủ, nơi cả mười task đạt và số liệu trong bản sao giống hệt bản chạy thật (36 dòng `paper_equity`, 2.311 dự đoán). Lần thử cũng lộ ra một hành vi bất ngờ: **bật DAG sau 15:30 sẽ chạy ngay một lần** cho khung giờ gần nhất, dù `catchup=False`. Vì vậy DAG được tạo ở trạng thái tạm dừng, và quy trình chuyển đổi phải tắt Task Scheduler trước.

:::bai-hoc
**Công cụ điều phối mạnh hơn chưa chắc là lựa chọn đúng.** Task Scheduler đã chạy ổn nhiều ngày. Airflow thêm nhiều thành phần có thể hỏng cho một pipeline chỉ cần chạy một lần mỗi ngày. Chuyển chỉ có lý khi lợi ích (thử lại, quan sát) lớn hơn rủi ro, và không nên làm giữa phép thử đang chạy.
:::

## 15.6 MLflow và theo dõi thí nghiệm

Hàng chục thí nghiệm của giai đoạn 2.0 được lưu bằng cách ghi tay file JSON. MLflow lưu tham số, số liệu, báo cáo và phiên bản mã nguồn của mỗi lần chạy để so sánh và truy lại được. Cách tích hợp được thiết kế quanh một nguyên tắc: **không bao giờ làm ảnh hưởng đến đường chạy thật**.

- **Môi trường riêng.** MLflow chỉ cài trong `.venv-mlflow`, ghim đúng phiên bản pandas, numpy, lightgbm theo `requirements.lock`. Môi trường chạy thật không đổi một gói nào (kiểm chứng bằng cách so danh sách thư viện của nó trước và sau).
- **Lớp bao mỏng, mặc định không làm gì.** `src/research/tracking.py` là no-op khi không có MLflow, và lỗi của MLflow chỉ ghi cảnh báo, không bao giờ chặn nghiên cứu.
- **Chỉ module nghiên cứu mới gọi.** `daily_run.py`, sổ lệnh ảo, pipeline và Airflow không import nó.
- **Kho riêng** `mlflow-data/`, tách khỏi `data/`, `models/`, `reports/`.
- **Nạp lại lịch sử.** Script `mlflow_backfill.py` đọc 12 báo cáo nghiên cứu cũ và nạp vào MLflow (có đối chiếu số liệu với file gốc; chạy lại thì bỏ qua báo cáo đã nạp).

:::loi
**Thư mục trùng tên thư viện.** Kho lúc đầu tên `mlflow/`, trùng với thư viện `mlflow`. Khi thư mục gốc dự án nằm trong đường dẫn nhập, Python coi thư mục đó là một gói rỗng, nên `import mlflow` trong môi trường thật (không có MLflow) **thành công giả**. Hậu quả bị `try/except` chặn, nhưng hàm kiểm tra "MLflow có bật không" trả lời sai. Test bắt được. Sửa: đổi tên thành `mlflow-data/` (dấu gạch ngang nên không nhập được) và kiểm tra thêm `hasattr(mlflow, "start_run")`.
:::

## 15.7 Thông báo, báo cáo tuần và danh mục bóng

Ba tính năng vận hành thêm vào hệ thống:

- **Thông báo đa kênh** (`src/notify/channels.py`): email, ntfy, Teams, Slack, Discord, WhatsApp, Telegram. Kênh nào điền trong `.env` thì gửi qua kênh đó; kênh lỗi không làm hỏng kênh khác. Đường dẫn webhook phải đúng tên miền của dịch vụ, chỉ HTTPS, không đi theo chuyển hướng, và bí mật được che trong log.
- **Báo cáo tuần** (`src/paper/weekly.py`): khi một tuần khép lại, tự tạo báo cáo gồm lợi nhuận từng danh mục, RankIC thực tế kèm t-stat trên các điểm không chồng lấn, **độ lệch dữ liệu đầu vào** (PSI) và sức khoẻ pipeline.
- **Danh mục bóng** (`model_10_r5`): chạy song song, được chạy lại từ phiên đầu tiên bằng đúng bảng xếp hạng đã lưu, nên kết quả giống hệt như thể nó có mặt từ đầu mà không cần train lại. Có test đối chiếu điều này.

Về PSI: so phân phối từng đầu vào trong tuần với dữ liệu mô hình đã học. Bản đầu báo động quá nhiều vì các đặc trưng chậm (như động lượng 12 tháng) của mọi mã cùng trôi theo thị trường, nên tuần nào PSI cũng lớn. Cách sửa: so PSI tuần này với **mức thường gặp của chính đặc trưng đó** trong lịch sử (phân vị 95% của các cửa sổ cùng độ dài), và chỉ báo bất thường khi vượt mức ấy.

## 15.8 Thay đổi hệ thống đang chạy mà không phá phép thử

Cả chương này được làm trong lúc phép thử tiền ảo chạy. Quy trình cách ly, có thể dùng cho bất kỳ hệ thống nào đang chạy thật:

1. **Dấu vân tay trước.** Tính SHA-256 của mọi thứ nằm trên đường chạy thật (mô hình, cấu hình, mã, danh sách thư viện của môi trường) trước khi bắt đầu.
2. **Dấu vân tay sau.** So lại ở cuối. Ở lượt MLflow, 23/23 mục giống hệt.
3. **Môi trường riêng** cho công cụ mới, ghim theo `requirements.lock`.
4. **Bản sao dữ liệu** để thử chạy đầy đủ; dữ liệu thật chỉ gắn chế độ **chỉ đọc**.
5. **Tránh khung giờ chạy thật** khi chạy việc nặng.
6. **Mặc định tắt.** DAG tạm dừng, MLflow no-op, tính năng mới không bật cho đến khi chủ ý bật.
7. **Nói rõ cái gì đã thay đổi** ở các lượt trước (chưa commit) và cái gì không đổi ở lượt này.

:::bai-hoc
**Bằng chứng tốt hơn lời cam đoan.** "Tôi không đụng vào nó" chỉ có giá trị khi kèm một phép so sánh có thể kiểm tra lại.
:::

## 15.9 Bài tập chương 15

:::bai-tap
**Bài 15.1 [code].** Chạy `bt12_sql_rankic.py`. Giải thích vì sao `live_ic.sql` tính hạng bằng `RANK() + (số giá trị trùng − 1) / 2`, và điều gì sai nếu chỉ dùng `RANK()` khi lợi nhuận có nhiều giá trị bằng 0.

**Bài 15.2.** Viết truy vấn SQL (không dùng pandas) trả về, cho mỗi danh mục, số phiên liên tiếp gần nhất mà `positions = 0`. Gợi ý: kỹ thuật của `run_streaks.sql`.

**Bài 15.3.** Vì sao `paper_trade` đặt `retries=0` còn `fetch_prices` đặt `retries=2`? Nêu điều kiện để một bước được thử lại an toàn.

**Bài 15.4.** Thiết kế quy trình **chuyển** từ Task Scheduler sang Airflow trên dữ liệu thật mà không bỏ lỡ phiên nào và không chạy hai nơi cùng lúc. Nêu từng bước, điều kiện để tiến, và cách quay lại nếu hỏng.

**Bài 15.5.** Mô tả một cách khác ngoài môi trường ảo riêng để cách ly MLflow khỏi đường chạy thật (gợi ý: Docker), và so sánh ưu nhược điểm.
:::
