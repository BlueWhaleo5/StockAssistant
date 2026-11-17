"""Số liệu và cách vẽ từng hình trong tài liệu.

Số liệu lấy từ docs/PLAN.md, docs/RESEARCH_PLAN.md, reports/research/*.json và kết quả chạy các bài tập
(ngày 2026-11-06). Hình sụt giảm VN30 đọc thẳng từ data/raw/VN30.parquet.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

import charts

ROOT = Path(__file__).resolve().parents[2]


def _ts(s: str) -> pd.Timestamp:
    return pd.Timestamp(s)


def pipeline() -> str:
    return charts.flow([[("Nguồn dữ liệu", "KBS, VCI"), ("Tải và kiểm tra", "fetch, quality"),
                         ("Đặc trưng, yếu tố", "22 + 17 đầu vào"), ("Mô hình xếp hạng", "LightGBM, 3 seed"),
                         ("Sổ lệnh ảo", "model_10, etf"), ("Báo cáo", "Telegram, dashboard")]],
                       label_text="Luồng xử lý hằng ngày của StockAssistant")


def lifecycle() -> str:
    return charts.flow([[("1. Giả thuyết", "viết ra trước"), ("2. Dữ liệu", "sạch, đúng thời điểm"),
                         ("3. Nghiên cứu", "từng yếu tố, IC"), ("4. Backtest", "như thật, ngoài mẫu")],
                        [("5. Kiểm tra độ bền", "seed, phí, từng năm"), ("6. Tiền ảo", "≥ 3 tháng"),
                         ("7. Tiền thật nhỏ", "đo trượt giá thật"), ("8. Mở rộng", "khi vẫn đạt")]],
                       label_text="Vòng đời một chiến lược định lượng")


def vn30_drawdown() -> str:
    close = pd.read_parquet(ROOT / "data/raw/VN30.parquet").set_index("date")["close"]
    dd = (close / close.cummax() - 1) * 100
    weekly = dd.iloc[::3]
    i = int(weekly.values.argmin())
    return charts.area(list(weekly.index), list(weekly.values), unit="%", ticks=[-50, -40, -30, -20, -10, 0],
                       note=(i, f"{charts.vn(weekly.iloc[i], 1)}% ({weekly.index[i]:%m/%Y})"),
                       label_text="Sụt giảm của VN30 so với đỉnh gần nhất, 2018–2026")


def dsr() -> str:
    items = [("1", 0.99), ("10", 0.82), ("50", 0.60), ("100", 0.50), ("270", 0.37), ("1.000", 0.24)]
    return charts.bars(items, unit="", decimals=2, tick_decimals=2, label=(0, 4), colors=charts.BLUE,
                       ref=(0.95, "Ngưỡng 0,95"), ticks=[0, 0.25, 0.5, 0.75, 1.0],
                       label_text="Deflated Sharpe của cùng một danh mục theo số cấu hình đã thử")


def hold_cost() -> str:
    items = [("Giữ 5 phiên", -0.04), ("Giữ 10 phiên", 0.32), ("Giữ 20 phiên", 1.06)]
    return charts.bars(items, unit="%", decimals=2, tick_decimals=1, label=(0, 1, 2), height=200, width=520,
                       label_text="Lợi nhuận mỗi vòng mua bán sau phí của một mã an toàn bất kỳ")


def overnight() -> str:
    cats = ["Mã an toàn\nbất kỳ", "A: GTGD ≥ 3×,\ntăng ≥ 4%", "B: A và VN-Index\ntrên MA50",
            "C: vượt đỉnh\n20 phiên", "D: mọi ứng viên"]
    return charts.grouped(cats, [("Mua ở giá đóng cửa ngày t (như nhãn cũ)", [0.33, 0.92, 1.13, 0.17, 0.81]),
                                 ("Mua ở giá mở cửa t+1 (thực tế)", [0.36, -0.55, -0.45, 0.06, -0.33])],
                          unit="%", decimals=2, tick_decimals=1, label=((0, 2), (1, 1)), height=270,
                          ticks=[-1.0, -0.5, 0, 0.5, 1.0, 1.5],
                          label_text="Lợi nhuận trung bình 5 phiên của mã xếp hạng 1, trước phí")


def seeds() -> str:
    items = [("Seed 42", 86.5), ("Seed 1", 0.9), ("Seed 2", -87.1), ("Seed 3", -66.4)]
    return charts.bars(items, unit="%", decimals=1, label=(0, 2), width=520, height=230,
                       label_text="Cùng thí nghiệm 1+2+3+4, chỉ đổi seed của LightGBM")


def walk_forward() -> str:
    raw = [("2018-03-20", "2021-03-04", "2021-03-22", "2021-09-17"),
           ("2018-09-20", "2021-08-31", "2021-09-20", "2022-03-18"),
           ("2019-03-20", "2022-03-03", "2022-03-21", "2022-09-19"),
           ("2019-09-20", "2022-08-31", "2022-09-20", "2023-03-17"),
           ("2020-03-20", "2023-03-02", "2023-03-20", "2023-09-19"),
           ("2020-09-21", "2023-08-31", "2023-09-20", "2024-03-19"),
           ("2021-03-22", "2024-03-04", "2024-03-20", "2024-09-19"),
           ("2021-09-20", "2024-09-04", "2024-09-20", "2025-03-19"),
           ("2022-03-21", "2025-03-04", "2025-03-20", "2025-09-19"),
           ("2022-09-20", "2025-09-04", "2025-09-22", "2026-03-19"),
           ("2023-03-20", "2026-03-04", "2026-03-20", "2026-09-18"),
           ("2023-09-20", "2026-09-03", "2026-09-21", "2026-11-06")]
    return charts.walk_forward([tuple(map(_ts, r)) for r in raw],
                               label_text="12 fold walk-forward của mô hình xếp hạng")


def ic_by_year() -> str:
    items = [("2021", 0.024), ("2022", 0.056), ("2023", 0.018), ("2024", 0.005), ("2025", 0.065), ("2026", 0.108)]
    return charts.bars(items, unit="", decimals=3, tick_decimals=2, label=(3, 5), colors=charts.BLUE,
                       ref=(0.044, "Trung bình ngoài mẫu 0,044"), ref_pos="legend", ticks=[0, 0.03, 0.06, 0.09, 0.12],
                       label_text="RankIC theo năm của model_10, giữ 10 phiên")


def quintiles() -> str:
    items = [("Nhóm 1\n(điểm thấp)", -0.38), ("Nhóm 2", -0.20), ("Nhóm 3", -0.04), ("Nhóm 4", 0.17),
             ("Nhóm 5\n(điểm cao)", 0.44)]
    return charts.bars(items, unit="%", decimals=2, tick_decimals=1, label=(0, 4), height=230,
                       ticks=[-0.5, -0.25, 0, 0.25, 0.5],
                       label_text="Lợi nhuận vượt trung bình mỗi kỳ 10 phiên theo 5 nhóm điểm của model_10")


def params() -> str:
    return charts.small_multiples([
        ("Số mã k", [("1", 12.1), ("5", 26.0), ("10", 15.1)]),
        ("Xét lại R phiên", [("5", -8.5), ("10", 40.8), ("20", 30.2)]),
        ("Vùng đệm", [("1", 11.7), ("2", 29.5)]),
        ("Lớp rủi ro", [("không", 5.0), ("VN30\n> MA200", 22.7), ("độ rộng\n> 50%", 26.3)]),
    ], ticks=[-20, -10, 0, 10, 20, 30, 40, 50], height=220,
        label_text="Trung vị tổng lợi nhuận ngoài mẫu theo từng tham số, trên mọi tín hiệu")


def capital() -> str:
    items = [("2 triệu", 4.8), ("10 triệu", 147.0), ("30 triệu", 114.0), ("100 triệu", 119.0)]
    return charts.bars(items, unit="%", decimals=0, label=(0, 1), colors=charts.BLUE, width=560, height=230,
                       ref=(51.3, "VN30 mua giữ +51,3%"), ref_pos="legend", ticks=[0, 40, 80, 120, 160],
                       label_text="Trung vị tổng lợi nhuận ngoài mẫu của họ model_10 theo vốn, chỉ lô chẵn")


def yearly() -> str:
    years = ["2021", "2022", "2023", "2024", "2025", "2026"]
    return charts.grouped(years, [("Họ model_10, vốn 10 triệu (trung vị)", [97, -4, 14, 6, 19, -12]),
                                  ("VN30 mua giữ", [28, -35, 13, 19, 51, -11])],
                          unit="%", decimals=0, label=((0, 0), (1, 4)), ticks=[-40, -20, 0, 20, 40, 60, 80, 100],
                          label_text="Lợi nhuận từng năm: danh mục mô hình so với VN30")


def seed_range() -> str:
    """Cùng một cấu hình tiền ảo, 10 mô hình train với 10 nhóm seed khác nhau (reports/research/distribution_full.json)."""
    import json

    rows = json.loads((ROOT / "reports/research/distribution_full.json").read_text(encoding="utf-8"))["rows"]
    vals = sorted(r["total_return"] * 100 for r in rows if r["config"] == "k5 R10 VN30")
    items = [(str(i + 1), v) for i, v in enumerate(vals)]
    med = float(pd.Series(vals).median())
    return charts.bars(items, unit="%", decimals=0, label=(0, 9), colors=charts.BLUE, width=560, height=230,
                       ref=(med, f"Trung vị +{charts.vn(med, 0)}%"), ref_pos="legend", ticks=[0, 50, 100, 150, 200],
                       label_text="Tổng lợi nhuận ngoài mẫu của cấu hình tiền ảo qua 10 mô hình (xếp từ thấp đến cao)")


def dag() -> str:
    return charts.flow([[("start", "khoá chạy, kiểm tra khoá"), ("refresh_universe", "danh sách mã"),
                         ("fetch_prices", "tải giá, thử lại 2 lần"), ("build_features", "đặc trưng"),
                         ("build_research", "yếu tố, nhãn")],
                        [("paper_trade", "sổ lệnh; mã 99 = bỏ qua"), ("notify", "gửi báo cáo"),
                         ("backup", "sao lưu"), ("weekly_report", "báo cáo tuần"),
                         ("finish", "ghi runs, luôn chạy")]],
                       label_text="DAG stock_daily: mười task, mỗi task một bước của pipeline")


FIGURES = {
    "pipeline": pipeline, "lifecycle": lifecycle, "vn30_drawdown": vn30_drawdown, "dsr": dsr,
    "hold_cost": hold_cost, "overnight": overnight, "seeds": seeds, "walk_forward": walk_forward,
    "ic_by_year": ic_by_year, "quintiles": quintiles, "params": params, "capital": capital, "yearly": yearly,
    "seed_range": seed_range, "dag": dag,
}
