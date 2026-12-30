"""H60 entry confidence. All historical outcomes are delayed until the exit open."""

import pandas as pd

from src.research.robustness import protocol

MODELS = ["ridge", "lightgbm", "lambdarank"]
H = 60
GAP = H + 1
WINDOW = 504
MIN_DATES = 60
MIN_PROB = 0.50


def votes(pred):
    """How many different model families put each name in the top decile?"""
    pct = pred.groupby("date")[MODELS].rank(pct=True)
    return pct.gt(0.9).sum(axis=1)


def confidence(pred, name, calendar):
    """Calibrate the frequency of a positive 60-session net return, not individual fills."""
    costs = protocol()["costs"]
    side = costs["fee_per_side"] + costs["open_slippage"]
    d = pred.sort_values(["date", name, "symbol"], ascending=[True, False, True]).groupby("date").head(15).copy()
    d["votes"] = votes(pred).loc[d.index]
    ret = (1 + d.ret_fwd_60) * (1 - side - costs["sell_tax"]) / (1 + side) - 1
    d["hit"] = (ret > 0).astype(float).where(ret.notna())
    d["net"] = ret
    daily = d.groupby(["date", "votes"]).hit.mean().unstack().reindex(index=calendar, columns=range(4))
    past = daily.shift(GAP).rolling(WINDOW, min_periods=1)
    n = past.count().fillna(0)
    prior = d.groupby("date").hit.mean().reindex(calendar).shift(GAP).rolling(WINDOW, min_periods=MIN_DATES).mean()
    # Equal weight per session. Shrink sparse buckets toward the unconditional history.
    p = (past.sum().add(prior * 20, axis=0) / (n + 20)).where(n >= MIN_DATES)
    pos = calendar.get_indexer(d.date)
    if (pos < 0).any():
        raise ValueError("Signal outside market calendar")
    d["prob"] = p.to_numpy()[pos, d.votes.to_numpy()]
    d["prior"] = d.date.map(prior)
    d["history_days"] = n.to_numpy()[pos, d.votes.to_numpy()]
    d["agree"] = d.votes >= 2
    d["accept"] = d.agree & (d.prob >= MIN_PROB)
    return d[["date", "symbol", "votes", "history_days", "prior", "prob", "agree", "accept", "hit", "net"]]


def calibration(table):
    rows = []
    for label, data in [("all", table), ("accept", table[table.accept]), ("reject", table[~table.accept])]:
        known = data.dropna(subset=["hit"])
        scored = known.dropna(subset=["prob", "prior"])
        rows.append(
            dict(
                bucket=label,
                candidates=len(data),
                known=len(known),
                scored=len(scored),
                hit_rate=known.hit.mean(),
                net=known.net.mean(),
                estimate=scored.prob.mean(),
                observed=scored.hit.mean(),
                brier=((scored.prob - scored.hit) ** 2).mean(),
                base_brier=((scored.prior - scored.hit) ** 2).mean(),
            )
        )
    return pd.DataFrame(rows)
