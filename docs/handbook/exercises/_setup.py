"""Cho phép chạy bài tập từ bất kỳ thư mục nào.

Thêm thư mục gốc dự án vào sys.path (để `import src...` chạy được), chuyển thư mục làm việc về đó
(để đường dẫn `data/...` đúng) và in tiếng Việt không lỗi trên terminal Windows.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
sys.stdout.reconfigure(encoding="utf-8")
