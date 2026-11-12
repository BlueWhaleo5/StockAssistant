"""Logger dùng chung: ghi ra console và logs/app.log (xoay vòng 5 file x 1 MB)."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from src.config import get_env, get_path

_FMT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(get_env("LOG_LEVEL", "INFO"))
    formatter = logging.Formatter(_FMT)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    file_handler = RotatingFileHandler(
        get_path("logs") / get_env("LOG_FILE", "app.log"), maxBytes=1_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.propagate = False
    return logger
