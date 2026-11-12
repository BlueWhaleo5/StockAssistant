"""Log khi chạy test ghi vào logs/test.log, không lẫn với logs/app.log của pipeline thật.

Đặt biến môi trường trước khi pytest nạp các module test (và logger của chúng).
"""
import os

os.environ["LOG_FILE"] = "test.log"
