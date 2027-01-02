"""P25 net attribution and P27 horizon and signal-age diagnostics."""

from collections import defaultdict

import numpy as np
import pandas as pd

from src.research.analysis import daily_rank_ic
from src.research.robustness import bootstrap


def attribution(fills, book):
    groups = defaultdict(lambda: dict(bought=0.0, sold=0.0, fees=0.0, mark=0.0, buys=0, sells=0))
    for row in fills:
        g = groups[row["symbol"]]
        buy = row["side"] == "buy"
        g["bought" if buy else "sold"] += row["value"]
        g["buys" if buy else "sells"] += 1
        g["fees"] += row["fees"]
    for symbol, position in book.positions.items():
        groups[symbol]["mark"] += position["shares"] * position["last_price"] * 1000
    if not groups:
        if not np.isclose(book.equity(), book.capital):
            raise ValueError("Missing execution history")
        return pd.DataFrame()
    out = pd.DataFrame.from_dict(groups, orient="index").rename_axis("symbol").reset_index()
    out["pnl"] = out.sold + out.mark - out.bought - out.fees
    out["return_points"] = out.pnl / book.capital
    if abs(out.pnl.sum() - (book.equity() - book.capital)) > 0.01:
        raise ValueError("Unreconciled attribution")
    positive = out.pnl.clip(lower=0)
    out["gain_share"] = positive / positive.sum() if positive.sum() else 0.0
    return out.sort_values("pnl", ascending=False)


def decay(bars, pred, out):
    # Restrict start dates across all horizons. Missing endpoints stay missing.
    prices = bars.pivot(index="date", columns="symbol", values="open").sort_index()
    prices = prices.where(bars.pivot(index="date", columns="symbol", values="volume") > 0)
    pos = prices.index.get_indexer(pred.date)
    col = prices.columns.get_indexer(pred.symbol)
    if (pos < 0).any() or (col < 0).any():
        raise ValueError("Incomplete price calendar")
    valid = pos + 121 < len(prices)
    d = pred[valid].copy()
    i, j = pos[valid] + 1, col[valid]
    px = prices.to_numpy()
    rows = []
    series = {}
    for h in (5, 10, 20, 60, 120):
        d["outcome"] = px[i + h, j] / px[i, j] - 1
        if h == 60 and not np.allclose(d.outcome, d.ret_fwd_60, equal_nan=True):
            raise ValueError("H60 targets changed")
        for n in ("ridge", "ensemble"):
            ic = daily_rank_ic(d, n, "outcome")
            series[f"{n}_{h}"] = ic
            top = d.groupby("date")[n].rank(pct=True) > 0.90
            excess = (d.loc[top].groupby("date").outcome.mean() - d.groupby("date").outcome.mean()).dropna()
            rows.append(
                dict(
                    model=n,
                    horizon=h,
                    sessions=len(ic),
                    first=ic.index.min(),
                    last=ic.index.max(),
                    mean_ic=ic.mean(),
                    top_excess=excess.mean(),
                    coverage=d.outcome.notna().mean(),
                )
            )
    pd.DataFrame(rows).to_csv(out / "horizons.csv", index=False)
    mat = pd.DataFrame(series).dropna()
    mat.to_csv(out / "daily_ic.csv")
    bootstrap(mat, 120).to_csv(out / "horizon_intervals.csv", index=False)
    rows = []
    for name in ("ridge", "ensemble"):
        ic = daily_rank_ic(pred, name, "ret_fwd_60")
        for year, g in ic.groupby(ic.index.year):
            rows.append(
                dict(
                    model=name,
                    year=year,
                    dates=len(g),
                    mean_ic=g.mean(),
                    positive=(g > 0).mean(),
                    first=g.index.min(),
                    last=g.index.max(),
                )
            )
    pd.DataFrame(rows).to_csv(out / "ic_year.csv", index=False)
    # Hold original rankings fixed. Compare successive non-overlapping 20-session holding intervals.
    rows = []
    for offset in range(0, 120, 20):
        d["slice"] = px[i + offset + 20, j] / px[i + offset, j] - 1
        for n in ("ridge", "ensemble"):
            ic = daily_rank_ic(d, n, "slice")
            rows.append(dict(model=n, age=offset, end=offset + 20, ic=ic.mean(), dates=len(ic)))
    pd.DataFrame(rows).to_csv(out / "age.csv", index=False)
