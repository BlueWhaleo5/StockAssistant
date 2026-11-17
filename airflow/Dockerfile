# Ảnh Airflow cho StockAssistant.
#
# Thư viện của dự án (pandas 3, numpy 2, LightGBM...) KHÔNG cài chung vào Python của Airflow: Airflow ghim phiên bản
# thư viện riêng và hai bộ hay xung đột. Thay vào đó dự án có một môi trường ảo riêng (venv-stock), và mỗi task
# gọi `venv-stock/bin/python -m src.pipeline.steps <bước>`. Cách này cũng tránh việc Airflow nạp pandas/LightGBM
# mỗi lần quét file DAG.
#
# Build từ thư mục gốc dự án (xem airflow/docker-compose.yml): context = gốc dự án.
FROM apache/airflow:3.3.2-python3.11

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
USER airflow

COPY --chown=airflow:0 requirements.txt requirements.lock /tmp/req/
# Bỏ nhóm phát triển và phần dashboard (streamlit, plotly): pipeline không cần.
RUN python -m venv /home/airflow/venv-stock \
    && grep -viE '^(pytest|ipykernel|streamlit|plotly)' /tmp/req/requirements.txt > /tmp/req/run.txt \
    && /home/airflow/venv-stock/bin/pip install --no-cache-dir -r /tmp/req/run.txt -c /tmp/req/requirements.lock

COPY --chown=airflow:0 pyproject.toml daily_run.py /opt/stockassistant/
COPY --chown=airflow:0 config /opt/stockassistant/config
COPY --chown=airflow:0 src /opt/stockassistant/src

ENV TZ=Asia/Ho_Chi_Minh
