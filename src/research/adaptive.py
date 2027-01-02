"""Point-in-time group selection, regime weights, and delayed quality alerts."""

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from src.models.train import walk_forward_splits
from src.research.analysis import daily_rank_ic
from src.research.confidence import GAP, MODELS, WINDOW, H
from src.research.lab_data import KEY, SLOW
from src.research.lab_models import design
from src.research.robustness import regime

TARGET = "ret_fwd_60"
GROUPS = {
    "flows": ["fnet_20", "order_imb_5"],
    "fundamentals": SLOW,
    "liquidity": [
        "avg_value20",
        "volume_ratio20",
        "value_ratio20",
        "value_ratio60",
        "amihud",
        "liquidity",
        "value_spike",
        "vol_trend",
    ],
    "risk": ["volatility20", "low_vol", "max_rev", "gap", "limit_up_streak", "limit_down_streak"],
    "momentum": ["mom_12_1", "mom_6_1", "mom_3", "high_52w", "trend_ma50", "consistency", "breakout20", "breakout250"],
}


def screen(frame):
    """One inner validation window per outer fold. Never select using its outer test labels."""
    d = frame.sort_values(KEY).reset_index(drop=True)
    x, y, _ = design(d, H)
    rows, blocks = [], []
    for train, test in walk_forward_splits(d.date, 3, 6, 6, gap=GAP):
        dates = pd.DatetimeIndex(d.date.loc[train].unique())
        if len(dates) < 126 + GAP + 60:
            raise ValueError("Insufficient inner history")
        fit = train[y.loc[train].notna()]
        early = fit[d.date.loc[fit] < dates[-126 - GAP]]
        valid = fit[d.date.loc[fit] >= dates[-126]]
        inner = d.loc[valid, ["date", TARGET]].copy()
        pred = d.loc[test, KEY].copy()
        scores = {}
        for key, drop in {"full": [], **GROUPS}.items():
            cols = x.columns.difference(drop, sort=False)
            for tr, te, dest in [(early, valid, inner), (fit, test, pred)]:
                model = Ridge(alpha=100).fit(x.loc[tr, cols], y.loc[tr])
                dest[key] = model.predict(x.loc[te, cols])
            scores[key] = daily_rank_ic(inner, key, TARGET).mean()
        best = max(scores, key=scores.get)
        choice = best if scores[best] > scores["full"] + 0.002 else "full"
        pred["selected"] = pred[choice]
        rows.append(
            dict(
                test_start=pred.date.min(),
                test_end=pred.date.max(),
                train_end=d.date.loc[fit].max(),
                inner_end=d.date.loc[early].max(),
                validation_start=inner.date.min(),
                omit=choice,
                **scores,
            )
        )
        blocks.append(pred)
    return pd.concat(blocks, ignore_index=True), pd.DataFrame(rows)


def dynamic_weights(pred, market, names=MODELS):
    # regime() shifts yesterday's signal to today's return, so this is conservative by one session.
    idx = market.index
    states = regime(market.vn30).fillna("cold")
    mat = pd.DataFrame({n: daily_rank_ic(pred, n, TARGET) for n in names}).reindex(idx).shift(GAP)
    prior = mat.rolling(WINDOW, min_periods=60).mean().fillna(0)
    expected = prior.copy()
    for state in states.unique():
        same = mat.where(states.eq(state).shift(GAP, fill_value=False), axis=0)
        window = same.rolling(WINDOW, min_periods=1)
        post = (window.sum().fillna(0) + 60 * prior) / (window.count().fillna(0) + 60)
        expected.loc[states == state] = post.loc[states == state]
    weights = np.exp(8 * expected.clip(-0.15, 0.15))
    weights = weights.div(weights.sum(axis=1), axis=0)
    return weights.assign(regime=states)


def blend(pred, weights, names=MODELS):
    pct = pred.groupby("date")[names].rank(pct=True)
    w = weights.loc[pred.date, names].to_numpy()
    return (pct.to_numpy() * w).sum(axis=1)


def drift(pred, name, calendar):
    """Score distribution PSI and realized rolling RankIC. No automatic model changes."""
    dates = calendar[calendar >= pred.date.min()]
    if len(dates) <= 126:
        raise ValueError("Need more than 126 sessions")
    first = pred.loc[pred.date < dates[126], name]
    cuts = np.unique(first.quantile(np.arange(0.1, 1, 0.1)).to_numpy())
    bucket = np.searchsorted(cuts, pred[name])
    hist = pd.crosstab(pred.date, bucket).reindex(index=dates, columns=range(len(cuts) + 1), fill_value=0)
    ref = hist.iloc[:126].sum() + 0.5
    ref = ref / ref.sum()
    recent = hist.rolling(63).sum() + 0.5
    recent = recent.div(recent.sum(axis=1), axis=0)
    psi = ((recent - ref) * np.log(recent / ref)).sum(axis=1, min_count=1)
    psi.iloc[:126] = np.nan
    matured = daily_rank_ic(pred, name, TARGET).reindex(dates).shift(GAP)
    ic = matured.rolling(63, min_periods=50).mean()
    return pd.DataFrame(
        dict(date=dates, model=name, psi=psi, ic63=ic, distribution_alert=psi > 0.2, quality_alert=ic < 0)
    ).reset_index(drop=True)
