"""P36 controls: varying initial cash, restart dates and board-lot utility."""

from pathlib import Path

import pandas as pd

from src.research.execution import Rule, ranks_for, replay
from src.research.restarts import windows
from src.research.small_capital import LotPlanner


def capital_checks(p, market, quotes, out: Path):
    grid = []
    for k, name in ((1, "ridge"), (5, "ensemble")):
        ranks = ranks_for(p, name)
        amounts = [1, 1.25, 1.5, 1.75, 1.9, 1.95, 1.98, 1.99, 2, 2.01, 2.02, 2.05, 2.1, 2.25, 2.5, 3, 4, 5]
        if k == 5:
            amounts = [1, 1.5, 1.9, 2, 2.1, 2.5, 3, 5]
        for size in amounts:
            for mode in ("commit", "wide", "fit", "unit"):
                alloc = LotPlanner(mode) if mode != "commit" else None
                initial = round(size * 1e6) * k
                s, _, _, _, _, _ = replay(k, Rule(), market, quotes, ranks, initial=initial, allocator=alloc)
                grid.append(dict(k=k, capital=initial, method=mode, **s))
    pd.DataFrame(grid).to_csv(out / "capital.csv", index=False)


def starts(p, market, quotes, out):
    rows = []
    for k, base in ((1, "ridge"), (5, "ensemble")):
        for model in (base, "relative", "beat"):
            ranks = ranks_for(p, model)
            for dates in windows(market.index):
                sample = market.loc[dates]
                for method in ("commit", "wide", "fit", "unit") if model == base else ("commit", "fit"):
                    allocator = LotPlanner(method) if method != "commit" else None
                    stats, _, _, _, _, _ = replay(k, Rule(), sample, quotes, ranks, allocator=allocator)
                    label = method if model == base else model + ("_fit" if method == "fit" else "")
                    rows.append(
                        dict(
                            k=k,
                            method=label,
                            start=dates[0],
                            end=dates[-1],
                            vn30=sample.vn30.iloc[-1] / sample.vn30.iloc[0] - 1,
                            **stats,
                        )
                    )
    df = pd.DataFrame(rows)
    df.to_csv(out / "windows.csv", index=False)
    result = []
    for (k, method), g in df.groupby(["k", "method"]):
        base = df[(df.k == k) & (df.method == "commit")].set_index("start").total_return
        diff = g.set_index("start").total_return - base
        result.append(
            dict(
                k=k,
                method=method,
                n=len(g),
                median=g.total_return.median(),
                worst=g.total_return.min(),
                best=g.total_return.max(),
                losses=(g.total_return < 0).sum(),
                beat_vn30=(g.total_return > g.vn30).sum(),
                beat_p24=(diff > 1e-10).sum(),
                ties=(diff.abs() < 1e-10).sum(),
                median_delta=diff.median(),
            )
        )
    pd.DataFrame(result).to_csv(out / "window_summary.csv", index=False)


def trace_lots(p, market, quotes, out):
    """Reconcile the first plan divergence for small changes around VND 2 million."""
    from json import loads

    ranks = ranks_for(p, "ridge")
    logs = {}
    nav = {}
    for amount in [2_000_000, 1_990_000, 2_010_000]:
        _, v, j, _, _, _ = replay(1, Rule(), market, quotes, ranks, initial=amount, allocator=LotPlanner("fit"))
        logs[amount] = j
        nav[amount] = v
    rows = []
    for amount in [1_990_000, 2_010_000]:
        for date, a, b in zip(market.index, logs[2_000_000], logs[amount]):
            if a["buy_plan"] != b["buy_plan"] or a["sell_plan"] != b["sell_plan"]:
                for cash, entry in [(2_000_000, a), (amount, b)]:
                    for sym in ranks[date][:15]:
                        bar = quotes[date].get(sym)
                        if bar is not None:
                            rows.append(
                                dict(
                                    scenario=amount,
                                    initial=cash,
                                    date=date,
                                    symbol=sym,
                                    rank=ranks[date].index(sym) + 1,
                                    close=bar.close,
                                    nav=entry["nav"],
                                    cash=entry["cash"],
                                    planned=loads(entry["buy_plan"]).get(sym, 0),
                                    sell=loads(entry["sell_plan"]).get(sym, 0),
                                )
                            )
                break
    pd.DataFrame(rows).to_csv(out / "lot_divergence.csv", index=False)
    pd.DataFrame(nav).to_csv(out / "lot_nav.csv")
