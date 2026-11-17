# MLflow: theo dõi thí nghiệm nghiên cứu

MLflow lưu lịch sử mọi thí nghiệm nghiên cứu (tham số, số liệu, báo cáo JSON, phiên bản mã nguồn) để so sánh và truy lại
được sau này, thay cho việc đọc từng file `reports/research/*.json`.

## Nguyên tắc: không bao giờ chạm vào phép thử tiền ảo đang chạy

- **Môi trường riêng.** MLflow chỉ cài trong `.venv-mlflow`. `.venv` (môi trường Task Scheduler dùng để chạy pipeline thật)
  không có MLflow và không bị đổi. `.venv-mlflow` ghim đúng phiên bản pandas, numpy, lightgbm... theo `requirements.lock`
  nên kết quả nghiên cứu trong đó giống hệt môi trường thật.
- **Không nằm trên đường chạy thật.** Chỉ các module nghiên cứu (`distribution`, `flow_factors`, `fundamental_factors`,
  `p2b`, `sectors`, `survivorship`) gọi `src/research/tracking.py`. `daily_run.py`, `src/paper/`, `src/pipeline/`
  và Airflow không import nó. Không có MLflow thì mọi lời gọi là no-op; lỗi của MLflow chỉ ghi cảnh báo, không chặn nghiên cứu.
- **Kho riêng.** Mọi thứ nằm trong `mlflow-data/` (SQLite + artifacts; tên có dấu gạch ngang để không che thư viện `mlflow`), tách khỏi `data/`, `models/`, `reports/`.
- **Không ghi nhận mô hình tiền ảo.** `models/paper_model.pkl` không được đọc hay đăng ký vào MLflow.

## Dùng

```powershell
scripts\mlflow_ui.ps1                                            # giao diện: http://127.0.0.1:5000 (chỉ máy này)
.venv-mlflow\Scripts\python.exe scripts\mlflow_backfill.py       # nạp lại các báo cáo nghiên cứu đã có (an toàn chạy lại)
# Chạy một nghiên cứu mới và tự ghi vào MLflow (dùng môi trường riêng):
.venv-mlflow\Scripts\python.exe -m src.research.distribution --variant full --groups 10
```

Tránh chạy nghiên cứu nặng trong khung 15:25–16:00 để không làm chậm lần chạy tiền ảo hằng ngày.

## Cài lại môi trường

```powershell
& "C:\Program Files\Python311\python.exe" -m venv .venv-mlflow
# bỏ nhóm phát triển khỏi requirements.txt, cài kèm mlflow, ràng buộc theo bản đã kiểm chứng:
.venv-mlflow\Scripts\python.exe -m pip install -r <requirements-không-có-pytest-ipykernel> mlflow -c requirements.lock
```

## Các experiment

| Experiment | Nội dung |
|---|---|
| `r1_factors`, `r2_model_rank`, `r3_r4_combos`, `robustness_model10`, `largecap`, `capital` | Nghiên cứu R1–R4 ban đầu (nạp lại từ báo cáo cũ) |
| `p3_survivorship` | Sai lệch sống sót: base, former, full |
| `seed_distribution` | Phân phối kết quả qua nhiều nhóm seed |
| `p1_flows`, `p2_fundamentals`, `p2b_fundamentals_ranked`, `p7_sectors` | Các hướng mở rộng giai đoạn 2.0 |

Mỗi run gắn nhãn `git.commit` và `git.dirty` để biết mã nguồn nào đã tạo ra kết quả; run nạp lại từ báo cáo cũ có nhãn
`backfilled=true` và `source_file`.
