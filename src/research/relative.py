"""P35 benchmark-relative labels and daily benchmark attribution."""

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from src.models.train import walk_forward_splits
from src.research.execution import KEY
from src.research.lab_models import design
from src.research.robustness import settings


def align_index(raw, bars):
    if raw.date.duplicated().any():
        raise ValueError("Duplicate VN30 session")
    ref = bars.drop_duplicates("date").set_index("date").vn30.sort_index()
    idx = raw.set_index("date")[["open", "close"]].reindex(ref.index)
    if not np.isfinite(idx).all().all() or (idx <= 0).any().any() or not np.allclose(idx.close, ref, atol=1e-7, rtol=0):
        raise ValueError("Missing or inconsistent VN30 history")
    return idx


def relative_models(frame, pred, idx):
    d = frame.sort_values(KEY).reset_index(drop=True)
    x, _, _ = design(d, 60)
    benchmark = idx.open.shift(-61) / idx.open.shift(-1) - 1
    costs = settings(1)["costs"]
    side = costs["open_slippage"] + costs["fee_per_side"]
    net = (1 + d.ret_fwd_60) * (1 - side - costs["sell_tax"]) / (1 + side) - 1
    excess = net - d.date.map(benchmark)
    if (net.notna() & excess.isna()).any():
        raise ValueError("Benchmark horizon mismatch")
    y = pd.DataFrame(
        dict(
            absolute=net.clip(-0.5, 0.5),
            relative=excess.clip(-0.5, 0.5),
            beat=(excess > 0).astype(float).where(excess.notna()),
        )
    )
    scores = pd.DataFrame(index=d.index, columns=y.columns, dtype=float)
    folds = []
    for tr, te in walk_forward_splits(d.date, 3, 6, 6, gap=61):
        fit = tr[excess.loc[tr].notna()]
        end = d.date.loc[fit].max()
        mature = idx.index[idx.index.get_loc(end) + 61]
        if mature >= d.date.loc[te].min():
            raise ValueError("Unmatured training label")
        model = Ridge(alpha=100).fit(x.loc[fit], y.loc[fit])
        scores.loc[te] = model.predict(x.loc[te])
        folds.append(
            dict(train_end=end, last_exit=mature, start=d.date.loc[te].min(), end=d.date.loc[te].max(), rows=len(fit))
        )
    signals = pd.concat([d[KEY], scores], axis=1).assign(excess60=excess)
    q = pred.merge(signals, on=KEY, how="left", validate="1:1").sort_values(KEY).reset_index(drop=True)
    if not np.isfinite(q[y.columns]).all().all():
        raise ValueError("Forecast mismatch")
    return q, pd.DataFrame(folds)


def attribution(journal, tx, quotes, idx):
    """Link daily differences through the closing benchmark. Selection includes stock-specific gaps."""
    fills = {}
    for t in tx:
        fills.setdefault(t["date"], []).append(t)
    initial = journal[0]["nav"]
    units = {}
    marks = {}
    prev_equity = initial
    start = pd.Timestamp(journal[0]["date"])
    finish = pd.Timestamp(journal[-1]["date"])
    prev_index = idx.at[start, "close"]
    result = []
    for row in journal[1:]:
        day = row["date"]
        stamp = pd.Timestamp(day)
        q = quotes[stamp]
        opening, closing = idx.loc[stamp, ["open", "close"]]
        gap = opening / prev_index - 1
        intraday = closing / opening - 1
        overnight_value = sum(shares * marks[s] * 1000 for s, shares in units.items())
        fee = 0.0
        for t in fills.get(day, []):
            s = t["symbol"]
            units[s] = units.get(s, 0) + (1 if t["side"] == "buy" else -1) * t["shares"]
            if not units[s]:
                del units[s]
            fee += t["fees"]
        value = sum(shares * (q[s].open if s in q else marks[s]) * 1000 for s, shares in units.items())
        marks = {s: (q[s].close if s in q else marks[s]) for s in units}
        gross = (row["nav"] - prev_equity + fee) / prev_equity
        mkt = closing / prev_index - 1
        proxy = (overnight_value * gap + value * intraday) / prev_equity
        link = prev_equity / initial * idx.at[finish, "close"] / closing
        result.append(
            dict(
                date=day,
                exposure=overnight_value / prev_equity,
                market=mkt,
                net=gross - fee / prev_equity,
                allocation=(proxy - mkt) * link,
                selection=(gross - proxy) * link,
                cost=-fee / prev_equity * link,
            )
        )
        prev_equity = row["nav"]
        prev_index = closing
    df = pd.DataFrame(result)
    actual = prev_equity / initial - idx.at[finish, "close"] / idx.at[start, "close"]
    if not np.isclose(df[["allocation", "selection", "cost"]].sum().sum(), actual, atol=1e-9, rtol=0):
        raise ValueError("Attribution does not reconcile")
    return df
