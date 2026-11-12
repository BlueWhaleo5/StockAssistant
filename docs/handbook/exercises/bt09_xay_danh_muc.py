"""Bài 9.2 và 9.4: Cùng một tín hiệu, cách xây danh mục quyết định kết quả; Deflated Sharpe theo số lần thử.

Vốn 10 triệu, chỉ lô chẵn, lớp rủi ro VN30 > MA200, giai đoạn ngoài mẫu. Chạy khoảng 10–20 giây.

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt09_xay_danh_muc.py
"""
import _setup  # noqa: F401
import json

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

from src.backtest.screener import load_panel
from src.config import get_settings
from src.research.portfolio import deflated_sharpe, simulate_topk
from src.research.run import IS_END, load_inputs, overlays

CAPITAL = 10_000_000
s = get_settings()
inp = load_inputs(s)
panel = load_panel(inp["prices"], inp["calendar"][inp["calendar"] >= IS_END])
overlay = overlays(inp, s)["VN30>MA200"]

universe = pd.read_parquet("data/processed/research.parquet", columns=["date", "symbol"])
model = universe.merge(pd.read_parquet("data/processed/research_model.parquet"), on=["date", "symbol"])
signal = (model[model["date"] >= IS_END].rename(columns={"model_10": "score"})[["date", "symbol", "score"]]
          .dropna())


def run(scores: pd.DataFrame, k: int, rebalance: int, buffer: int) -> tuple[pd.Series, dict]:
    eq, _, st = simulate_topk(panel, scores, CAPITAL, s["costs"], k, rebalance, buffer,
                              odd_lot=False, odd_slippage=0.0, overlay=overlay)
    return eq, st


print(f"{'k':>2} {'R':>3} {'đệm':>4} {'tổng':>8} {'vòng quay/năm':>14} {'phí/năm':>8}")
results = {}
for rebalance in (5, 10, 20):
    for buffer in (1, 2):
        eq, st = run(signal, 5, rebalance, buffer)
        results[(rebalance, buffer)] = eq
        print(f"{5:>2} {rebalance:>3} {buffer:>4} {eq.iloc[-1] / CAPITAL - 1:>8.1%} "
              f"{st['turnover_per_year']:>13.1f}x {st['costs_per_year']:>8.1%}")

rng = np.random.default_rng(0)
random_totals = []
for _ in range(10):
    eq, _ = run(signal.assign(score=rng.random(len(signal))), 5, 10, 2)
    random_totals.append(eq.iloc[-1] / CAPITAL - 1)
print(f"Ngẫu nhiên (10 lần, k=5, R=10, đệm 2): trung vị {np.median(random_totals):.1%}, "
      f"từ {min(random_totals):.1%} đến {max(random_totals):.1%}")

# Deflated Sharpe: cùng một chuỗi lợi nhuận, càng thử nhiều cấu hình thì càng khó tin là thật.
# Viết lại công thức cho dễ đọc; kết quả khớp src.research.portfolio.deflated_sharpe.
def dsr(r: pd.Series, n_trials: int, sd_trials: float) -> tuple[float, float]:
    """(Sharpe kỳ vọng lớn nhất nếu chỉ có may mắn qua n lần thử, xác suất Sharpe thật vượt mức đó)."""
    sr = r.mean() / r.std()
    emc = 0.5772156649                          # hằng số Euler–Mascheroni
    sr0 = 0.0 if n_trials == 1 else sd_trials * ((1 - emc) * norm.ppf(1 - 1 / n_trials)
                                                 + emc * norm.ppf(1 - 1 / (n_trials * np.e)))
    g3, g4 = skew(r), kurtosis(r, fisher=False)  # độ lệch và độ nhọn của lợi nhuận ngày
    z = (sr - sr0) * np.sqrt(len(r) - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    return sr0, float(norm.cdf(z))


daily = results[(10, 2)].pct_change().dropna()
trial_srs = [t["daily_sr"] for t in json.load(open("reports/research/combos.json", encoding="utf-8"))["trials"]]
sd = float(np.std(trial_srs, ddof=1))           # độ phân tán Sharpe giữa 270 lần thử của nghiên cứu
sr = daily.mean() / daily.std()
print(f"\nCấu hình R=10, đệm 2: Sharpe theo ngày {sr:.3f}, năm hoá {sr * np.sqrt(250):.2f}")
print(f"Độ lệch chuẩn Sharpe ngày giữa các lần thử: {sd:.3f}")
for n in (1, 10, 50, 100, 270, 1000):
    sr0, p = dsr(daily, n, sd)
    print(f"  Thử {n:>4} cấu hình: Sharpe 'may mắn' kỳ vọng {sr0:.3f}/ngày → Deflated Sharpe {p:.2f}")
print(f"Kiểm tra với hàm của dự án (270 lần thử): {deflated_sharpe(daily, [sr] + trial_srs[:269]):.2f}")
