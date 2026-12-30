"""Reconstruct the early snapshot benchmark for a sequential H10 attribution."""

from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.models.train import walk_forward_splits
from src.research.lab import simulate
from src.research.lab_data import KEY, adapt_history, prepare
from src.research.lab_models import design, tree_parameters
from src.research.robustness import market_inputs, protocol, settings


def snapshot_eligibility(bars, universe, members):
    """Preserve the original snapshot rule, including names present in both sources."""
    eligible = ~bars.symbol.isin(set(members.symbol) | set(universe.loc[universe.status == "unknown", "symbol"]))
    indices = bars.groupby("symbol").groups
    for row in members.itertuples():
        if row.symbol in indices:
            ix = indices[row.symbol]
            eligible.loc[ix[bars.loc[ix, "date"].between(row.start, row.end)]] = True
    return eligible


def snapshot(root: Path):
    cutoff = protocol()["train_cutoff"]

    def read(name):
        x = pd.read_parquet(root / (name + ".parquet"))
        return x[x.date <= cutoff]

    u = pd.read_parquet(root / "universe.parquet")
    prices = {s: read("raw/" + s) for s in u.symbol}
    m, t = read("raw/VNINDEX"), read("raw/VN30")
    x = adapt_history(dict(index=m, target=t, calendar=pd.DatetimeIndex(m.date).intersection(t.date), prices=prices))
    x["eligible"] = snapshot_eligibility(x, u, pd.read_parquet(root / "hose_membership.parquet"))
    return prepare(x, [10], 1e9, proxy=True)


def snapshot_experiments(root, out):
    f, bars, _ = snapshot(root)
    market, quotes = market_inputs(bars, f.date.min() + pd.DateOffset(years=3))
    nav = {}
    for name, first in [("snapshot", f.date.min()), ("aligned", pd.Timestamp("2018-04-02"))]:
        d = f.loc[f.date >= first].sort_values(KEY).reset_index(drop=True)
        x, y, _ = design(d, 10)
        parts = []
        for train, test in walk_forward_splits(d.date, 3, 6, 6, gap=11):
            fit = train[y.loc[train].notna()]
            model = lgb.LGBMRegressor(**tree_parameters(1)).fit(x.loc[fit], y.loc[fit])
            p = d.loc[test, [*KEY, "ret_fwd_10"]].copy()
            p["score"] = model.predict(x.loc[test])
            parts.append(p)
        pred = pd.concat(parts, ignore_index=True)
        for k in (1, 5):
            stats, eq, _ = simulate(pred, "score", 10, settings(k), market, quotes, None)
            nav[f"{name}_k{k}"] = eq / eq.iloc[0]
            print(name, k, stats["total_return"], flush=True)
    pd.DataFrame(nav).to_csv(out / "snapshot_nav.csv")


def attribution(out):
    baseline = pd.read_csv(out / "snapshot_nav.csv", index_col=0)
    rest = pd.read_csv(out / "ablation_nav.csv", index_col=0)
    rows = []
    for k in (1, 5):
        total = [baseline[f"{s}_k{k}"].iloc[-1] - 1 for s in ("snapshot", "aligned")]
        total.extend(rest[f"{s}_k{k}"].iloc[-1] - 1 for s in ("no_flow_1", "full_1", "full_pair"))
        for name, r, change in zip(
            ["snapshot", "aligned", "historical", "flows", "pair"], total, np.diff(total, prepend=total[0])
        ):
            rows.append(dict(k=k, stage=name, total_return=r, change=change))
    pd.DataFrame(rows).to_csv(out / "bridge.csv", index=False)
