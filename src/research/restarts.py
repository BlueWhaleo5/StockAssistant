"""P34. Counterfactual cash starts at fixed intervals, under identical execution assumptions."""

import pandas as pd

from src.research.execution import Rule, ranks_for, replay
from src.research.holding import ExitPolicy, edge_table


def windows(index, length=250, stride=63):
    if length < 1 or stride < 1:
        raise ValueError("Positive window and stride required")
    for start in range(0, len(index) - length, stride):
        yield index[start : start + length + 1]


def restarts(p, market, quotes, out):
    rows = []
    for k, name in [(1, "ridge"), (5, "ensemble")]:
        ranks = ranks_for(p, name)
        e = edge_table(p, name, k, market.index)
        edge = dict(zip(e.index, e.to_numpy()))
        for dates in windows(market.index):
            sub = market.loc[dates]
            for style in ("commit", "fixed20", "adaptive", "cost", "buffer4"):
                for bps in (0, 20):
                    est, _, _, _, _, _ = replay(
                        k, Rule(extra_bps=bps), sub, quotes, ranks, exit_policy=ExitPolicy(style, k, edge, bps)
                    )
                    rows.append(
                        dict(
                            strategy=f"{style}_k{k}",
                            start=dates[0],
                            end=dates[-1],
                            bps=bps,
                            k=k,
                            vn30=sub.vn30.iloc[-1] / sub.vn30.iloc[0] - 1,
                            **est,
                        )
                    )
    table = pd.DataFrame(rows)
    table.to_csv(out / "restarts.csv", index=False)
    stats = []
    for (key, bps), d in table.groupby(["strategy", "bps"]):
        base = table[(table.strategy == "commit_" + key.split("_")[-1]) & (table.bps == bps)]
        delta = d.set_index("start").total_return - base.set_index("start").total_return
        stats.append(
            dict(
                strategy=key,
                bps=bps,
                n=len(d),
                median=d.total_return.median(),
                worst=d.total_return.min(),
                best=d.total_return.max(),
                losses=(d.total_return < 0).sum(),
                beat_vn30=(d.total_return > d.vn30).sum(),
                beat_commit=(delta > 1e-10).sum(),
                ties=(delta.abs() <= 1e-10).sum(),
                median_delta=delta.median(),
            )
        )
    pd.DataFrame(stats).to_csv(out / "restart_summary.csv", index=False)
    return len(rows)
