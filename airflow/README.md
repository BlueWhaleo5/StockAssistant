# Airflow cho StockAssistant

Điều phối pipeline hằng ngày thành từng bước (task). Mục đích: thử lại từng bước khi lỗi mạng, nhìn thấy bước nào chậm hay
hỏng, bỏ qua phần sau khi không có phiên mới. Đây cũng là bài tập thực hành Airflow trên một dự án thật.

## Kiến trúc

```
Task Scheduler ──(lịch cũ, vẫn là bản chạy chính)──▶ daily_run.py ──┐
                                                                     ├──▶ cùng các hàm gốc (universe, fetch, live, ...)
Airflow (api-server, scheduler, dag-processor, postgres) ──▶ src/pipeline/steps.py ──┘
```

- Airflow chạy trong Docker, **không cài thư viện của dự án vào Python của Airflow** (hai bên ghim phiên bản khác nhau, hay
  xung đột). Dự án có môi trường ảo riêng `venv-stock` trong ảnh; mỗi task gọi
  `venv-stock/bin/python -m src.pipeline.steps <bước> --run-key <run_id>`.
- Trạng thái giữa các bước (danh sách mã lỗi, báo cáo, run_id) lưu ở `data/processed/pipeline/<run_id>.json`.
- Mã thoát 99 = "không cần làm tiếp": task thành `skipped` và các task sau bị bỏ qua (cuối tuần, ngày nghỉ).
- `finish` luôn chạy (`trigger_rule=all_done`): ghi kết quả vào bảng `runs` cho dashboard, gửi thông báo khi lỗi.
- Hai bên (Task Scheduler và Airflow) dùng chung khoá "running" trong bảng `runs`, nên lỡ chạy cùng lúc thì bên sau tự bỏ qua.

## Chạy

```powershell
python scripts\airflow_env.py                                       # tạo airflow\.env (lần đầu)
docker compose -f airflow\docker-compose.yml up -d --build
# http://127.0.0.1:8080  (tài khoản và mật khẩu: airflow\.env)
docker compose -f airflow\docker-compose.yml down                   # dừng, giữ dữ liệu Airflow
```

Thử mà không đụng danh mục tiền ảo thật: trỏ `STOCK_STATE` tới một **bản sao** của `data`, `models`, `logs`, `reports`
(ví dụ `$env:STOCK_STATE="D:\copy"`) trước khi `up`.

## Chuyển từ Task Scheduler sang Airflow

DAG tạo ra ở trạng thái **tạm dừng**. Chỉ chuyển khi đã chạy thử đủ tin cậy:

1. Chạy thử bằng bản sao dữ liệu, kích hoạt tay (Trigger) vài ngày, so kết quả với bản chạy chính.
2. Tắt tác vụ trong Task Scheduler.
3. Chuyển `STOCK_STATE` về dự án thật, bật (Unpause) DAG `stock_daily`.
4. Chỉ để MỘT nơi chạy.

**Bật (Unpause) DAG sau 15:30 sẽ chạy ngay một lần cho khung giờ 15:30 gần nhất** (Airflow xử lý lần chạy bị lỡ gần nhất dù `catchup=False`). Vì vậy chỉ bật DAG sau khi đã tắt Task Scheduler; còn nếu lần chạy của Task Scheduler hôm đó đã xong thì lần chạy thừa này vô hại (bước `paper_trade` báo "không có phiên mới" và bỏ qua). Ngoài ra, trạng thái bật/tạm dừng được lưu trong database của Airflow: trước khi tắt cụm khi đang thử, hãy `airflow dags pause stock_daily`.

Máy phải bật và Docker Desktop phải chạy lúc 15:30 (Airflow không thức dậy máy). Docker Desktop nên đặt "Start when you sign in".

## Bảo mật

- Giao diện chỉ mở trên `127.0.0.1:8080`; Postgres không mở cổng ra ngoài.
- Bí mật (mật khẩu, khoá Fernet, khoá JWT) sinh ngẫu nhiên vào `airflow/.env` (nằm trong `.gitignore`), không nằm trong ảnh.
- Kênh thông báo của dự án (`.env` ở gốc) được nạp vào container để task gửi tin được. Container Airflow vì vậy thấy các bí mật đó;
  chấp nhận được trên máy cá nhân, nhưng đừng đưa cụm này lên máy chủ dùng chung mà không đổi cách quản lý bí mật.
