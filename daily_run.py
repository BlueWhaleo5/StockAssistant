"""Giai đoạn 4: pipeline hằng ngày.

Thứ tự: cập nhật dữ liệu -> tạo đặc trưng -> dự đoán -> lưu SQLite -> gửi Telegram.
Bỏ qua nếu không có phiên giao dịch mới (cuối tuần, nghỉ lễ).

Chạy: python daily_run.py
"""
from src.utils.logging import get_logger

log = get_logger("daily_run")


def main() -> None:
    log.info("Bắt đầu pipeline hằng ngày")
    raise SystemExit("TODO Giai đoạn 4")


if __name__ == "__main__":
    main()
