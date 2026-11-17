"""python -m src.notify — gửi tin thử qua mọi kênh đã điền trong .env, in kết quả từng kênh."""
import sys

from src.notify.channels import CHANNELS, configured, send_each
from src.utils.console import utf8_stdout

utf8_stdout()
names = configured()
if not names:
    sys.exit("Chưa điền kênh nào trong .env. Các kênh hỗ trợ: " + ", ".join(CHANNELS)
             + ". Xem .env.example và src/notify/channels.py.")
result = send_each("StockAssistant: tin nhắn thử\nNếu bạn đọc được dòng này, kênh thông báo đã hoạt động.",
                   title="StockAssistant: tin nhắn thử")
for name, ok in result.items():
    print(f"{name:9s} {'đã gửi' if ok else 'LỖI, xem logs/app.log'}")
sys.exit(0 if all(result.values()) else 1)
