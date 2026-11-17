"""DAG hằng ngày của StockAssistant: dữ liệu → đặc trưng → tiền ảo → báo cáo.

Làm đúng việc của daily_run.py nhưng mỗi bước là một task riêng: Airflow thử lại từng bước khi lỗi mạng, hiện bước nào
chậm hay hỏng, và bỏ qua phần sau khi không có phiên mới (cuối tuần, ngày nghỉ lễ).

    start → refresh_universe → fetch_prices → build_features → build_research → paper_trade ─┬→ notify ──────┐
                                                                                             ├→ backup ──────┼→ finish
                                                                                             └→ weekly_report┘

- Mỗi task chạy `python -m src.pipeline.steps <bước>` trong môi trường ảo của dự án (xem airflow/Dockerfile).
- Mã thoát 99 = "không cần làm tiếp": task được đánh dấu skipped và các task sau bị bỏ qua.
- `finish` luôn chạy (kể cả khi bước trước lỗi): ghi kết quả vào bảng runs cho dashboard, gửi thông báo khi lỗi.
- `notify`, `backup`, `weekly_report` là bước phụ: lỗi thì task đỏ nhưng kết quả lần chạy vẫn tính theo phần chính.
- DAG được tạo ở trạng thái TẠM DỪNG. Chỉ bật khi đã tắt lịch cũ (Task Scheduler), để không chạy hai nơi cùng lúc.
"""
from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJECT = "/opt/stockassistant"
PYTHON = "/home/airflow/venv-stock/bin/python"
SKIP_EXIT = 99                    # phải khớp src.pipeline.steps.SKIP_EXIT


def step(name: str, **kwargs) -> BashOperator:
    """Một bước = một lệnh. run_id của Airflow làm khoá nối trạng thái giữa các bước của cùng một lần chạy."""
    return BashOperator(
        task_id=name,
        bash_command=f"cd {PROJECT} && {PYTHON} -m src.pipeline.steps {name} --run-key '{{{{ run_id }}}}'",
        skip_on_exit_code=SKIP_EXIT,
        **kwargs,
    )


with DAG(
    dag_id="stock_daily",
    description="Pipeline hằng ngày của StockAssistant (sau phiên HOSE)",
    schedule="30 15 * * 1-5",                                        # 15:30 các ngày làm việc, giờ Việt Nam
    start_date=pendulum.datetime(2026, 11, 16, tz="Asia/Ho_Chi_Minh"),
    catchup=False,                                                   # không chạy bù: live.daily đã tự xử lý bù từng phiên
    max_active_runs=1,
    is_paused_upon_creation=True,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=5)},
    tags=["stockassistant", "daily"],
    doc_md=__doc__,
) as dag:
    start = step("start", retries=0)
    refresh_universe = step("refresh_universe")
    fetch_prices = step("fetch_prices", retries=2, retry_delay=timedelta(minutes=10),
                        execution_timeout=timedelta(hours=1, minutes=30))        # tải tăng dần nên thử lại an toàn
    build_features = step("build_features", execution_timeout=timedelta(minutes=30))
    build_research = step("build_research", execution_timeout=timedelta(minutes=30))
    paper_trade = step("paper_trade", retries=0, execution_timeout=timedelta(minutes=30))   # ghi sổ lệnh: không tự thử lại
    notify = step("notify")
    backup = step("backup")
    weekly_report = step("weekly_report")
    finish = step("finish", retries=0, trigger_rule="all_done")

    start >> refresh_universe >> fetch_prices >> build_features >> build_research >> paper_trade
    paper_trade >> [notify, backup, weekly_report] >> finish
    start >> finish                  # nếu start bị bỏ qua hay lỗi sớm, finish vẫn chạy và tự bỏ qua nếu không có gì để ghi
