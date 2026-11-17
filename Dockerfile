# StockAssistant: pipeline hằng ngày và dashboard.
#
#   docker build -t stockassistant .                    ảnh chạy (mặc định: target runtime)
#   docker build --target dev -t stockassistant:dev .   thêm công cụ kiểm tra: ruff, mypy, pytest
#
# Ảnh KHÔNG chứa .env, dữ liệu hay mô hình; những thứ đó được gắn vào lúc chạy (xem docker-compose.yml).

# ---------------------------------------------------------------- runtime
FROM python:3.11-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Ho_Chi_Minh

# LightGBM cần thư viện OpenMP (libgomp) của hệ điều hành.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Cài thư viện trước khi chép mã nguồn, để sửa code không phải cài lại (lớp Docker được lưu đệm).
# requirements.txt chỉ ghi giới hạn tối thiểu; requirements.lock ghim đúng phiên bản đã kiểm chứng.
# Bỏ nhóm "Phát triển" (pytest, ipykernel): ảnh chạy không cần.
COPY requirements.txt requirements.lock ./
RUN grep -viE '^(pytest|ipykernel)' requirements.txt > requirements.run.txt \
    && pip install -r requirements.run.txt -c requirements.lock

COPY pyproject.toml daily_run.py ./
COPY config ./config
COPY src ./src
COPY dashboard ./dashboard
COPY .streamlit ./.streamlit

# Người dùng thường: nếu mã bị khai thác thì không có quyền root trong container.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p data models logs reports \
    && chown -R app:app /app
USER app

CMD ["python", "daily_run.py"]

# ---------------------------------------------------------------- dev
FROM runtime AS dev
USER root
RUN pip install pytest ruff mypy pandas-stubs types-requests types-PyYAML -c requirements.lock
COPY tests ./tests
RUN chown -R app:app /app
USER app
CMD ["sh", "-c", "ruff check && mypy && pytest"]
