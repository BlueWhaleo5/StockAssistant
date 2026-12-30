"""R1: phân tích yếu tố kiểu Alphalens — RankIC theo ngày, lợi nhuận 5 nhóm, tần suất đổi mã, sau phí.

Mọi lợi nhuận là mở cửa t+1 → mở cửa t+1+h (mua được thật), "vượt trội" là so với trung bình của
tập mã cùng ngày. Chỉ mua, không bán khống: thước đo chính là nhóm tốt nhất sau phí.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

QUANTILES = 5


def _demeaned_ranks(df: pd.DataFrame, col: str) -> pd.Series:
    r = df.groupby("date")[col].rank(pct=True)
    return r - r.groupby(df["date"]).transform("mean")


def daily_rank_ic(df: pd.DataFrame, factor: str, ret: str, min_names: int = 10) -> pd.Series:
    """Tương quan Spearman giữa yếu tố và lợi nhuận tương lai trong từng ngày."""
    d = df[["date", factor, ret]].dropna()
    d = d[d.groupby("date")[factor].transform("size") >= min_names]
    x, y = _demeaned_ranks(d, factor), _demeaned_ranks(d, ret)
    g = pd.DataFrame({"date": d["date"], "xy": x * y, "xx": x * x, "yy": y * y}).groupby("date").sum()
    return (g["xy"] / np.sqrt(g["xx"] * g["yy"])).dropna()


def quantile_labels(df: pd.DataFrame, factor: str, q: int = QUANTILES) -> pd.Series:
    """Nhóm 1..q theo yếu tố trong từng ngày (q = giá trị cao nhất)."""
    pct = df.groupby("date")[factor].rank(pct=True, method="first")
    return np.ceil(pct * q).clip(1, q)


def quantile_excess(df: pd.DataFrame, factor: str, ret: str, q: int = QUANTILES) -> pd.DataFrame:
    """Lợi nhuận vượt trội trung bình theo ngày × nhóm."""
    d = df[["date", factor, ret]].dropna().copy()
    d["excess"] = d[ret] - d.groupby("date")[ret].transform("mean")
    d["q"] = quantile_labels(d, factor, q)
    return d.groupby(["date", "q"])["excess"].mean().unstack()


def top_turnover(df: pd.DataFrame, factor: str, step: int, q: int = QUANTILES) -> float:
    """Tỉ lệ mã của nhóm cao nhất bị thay mới sau mỗi `step` phiên."""
    d = df[["date", "symbol", factor]].dropna().copy()
    if d.empty:
        return float("nan")
    d["q"] = quantile_labels(d, factor, q)
    dates = np.sort(d["date"].unique())[::step]
    tops = d[(d["q"] == q) & d["date"].isin(dates)].groupby("date")["symbol"].apply(set)
    changes = [1 - len(a & b) / len(b) for a, b in zip(tops.iloc[1:], tops.iloc[:-1]) if b]
    return float(np.mean(changes)) if changes else float("nan")


def hac_mean(series: pd.Series, lag: int) -> dict:
    """Bartlett/Newey-West inference on the daily mean, allowing overlapping labels."""
    x = series.dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 3:
        return {"hac_t": None, "ci95": None}
    mean = float(x.mean())
    u = x - mean
    lag = min(n - 1, lag)
    var = u @ u + 2 * sum((1 - j / (lag + 1)) * (u[j:] @ u[:-j]) for j in range(1, lag + 1))
    se = float(np.sqrt(max(0, var)) / n)
    return {"hac_t": mean / se if se > 1e-15 else None, "ci95": [mean - 1.96 * se, mean + 1.96 * se]}


def ic_summary(ic: pd.Series, step: int) -> dict:
    """Trung bình IC; t-stat tính trên mẫu cách nhau `step` phiên (không chồng lấn nhãn)."""
    sample = ic.iloc[::step]
    t = sample.mean() / sample.std() * np.sqrt(len(sample)) if len(sample) > 2 and sample.std() > 0 else 0.0
    return {"ic_mean": float(ic.mean()), "ic_pos": float((ic > 0).mean()), "t_stat": float(t),
            "n_days": int(len(ic)), **hac_mean(ic, step - 1)}


def analyze_factor(df: pd.DataFrame, factor: str, horizons: list[int], round_trip: float,
                   periods: dict[str, tuple]) -> dict:
    """Kết quả cho từng giai đoạn × khoảng giữ. df cần cột fwd_ret_<h>."""
    out = {}
    signs: dict[int, bool] = {}
    for period, (start, end) in sorted(periods.items(), key=lambda item: item[1][0]):
        part = df[(df["date"] >= start) & (df["date"] < end)]
        res = {}
        for h in horizons:
            ret = f"fwd_ret_{h}"
            sample = part
            if period == "in_sample":
                days = np.sort(part["date"].unique())
                sample = part[part["date"].isin(days[:-(h + 1)])]
            ic = daily_rank_ic(sample, factor, ret)
            qx = quantile_excess(sample, factor, ret).reindex(columns=range(1, QUANTILES + 1))
            top, bottom = float(qx[QUANTILES].mean()), float(qx[1].mean())
            if period == "in_sample":
                signs[h] = bool(ic.mean() >= 0)
            positive = signs.get(h, True)
            best = top if positive else bottom
            side = sample if positive else sample.assign(**{factor: -sample[factor]})
            turnover = top_turnover(side, factor, h)
            res[str(h)] = {
                **ic_summary(ic, h),
                "quantile_excess": {str(int(k)): float(v) for k, v in qx.mean().items()},
                "spread": top - bottom,
                "monotonic": float(pd.Series(qx.mean().to_numpy()).corr(pd.Series(range(QUANTILES)),
                                                                         method="spearman")),
                "direction": 1 if positive else -1, "top_turnover": turnover,
                "best_side_excess": best,
                "best_side_net": best - turnover * round_trip,
                "best_side_net_annual": (best - turnover * round_trip) * 250 / h,
                "ic_by_year": {str(y): float(v) for y, v in ic.groupby(ic.index.year).mean().items()},
            }
        out[period] = res
    return out
