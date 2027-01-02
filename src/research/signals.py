"""P29 cross-sectional signals and P31 delayed meta-labels."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.models.train import walk_forward_splits
from src.research.analysis import daily_rank_ic
from src.research.confidence import votes
from src.research.execution import KEY
from src.research.lab_models import design
from src.research.robustness import settings

FACTORS = ["close_location", "overnight_reversal", "downside", "intraday_trend"]


def factors(bars):
    b = bars.sort_values(["symbol", "date"])
    b = b.loc[b.volume > 0, KEY + ["open", "close", "low", "high"]].copy()
    prev = b.groupby("symbol").close.shift()
    spread = b.high - b.low
    b["close_location"] = ((b.close - b.low) / spread.where(spread > 0)).fillna(0.5)
    b["overnight_reversal"] = 1 - b.open / prev
    b["downside"] = (b.close / prev - 1).clip(upper=0) ** 2
    b["intraday_trend"] = np.log(b.close / b.open)
    for col, days in zip(FACTORS, [10, 5, 20, 20]):
        b[col] = b.groupby("symbol")[col].transform(lambda v, days=days: v.rolling(days).mean())
    b.downside = -np.sqrt(b.downside)
    return b[KEY + FACTORS]


def augment(frame, bars, pred):
    d = frame.sort_values(KEY).reset_index(drop=True)
    d = d.merge(factors(bars), on=KEY, how="left", validate="1:1")
    x, y, _ = design(d, 60)
    x[FACTORS] = d.groupby("date")[FACTORS].rank(pct=True).fillna(0.5) - 0.5
    d["expanded"] = np.nan
    weights = []
    for tr, te in walk_forward_splits(d.date, 3, 6, 6, gap=61):
        fit = tr[y.loc[tr].notna()]
        m = Ridge(alpha=100).fit(x.loc[fit], y.loc[fit])
        d.loc[te, "expanded"] = m.predict(x.loc[te])
        weights.append(
            dict(
                start=d.date.loc[te].min(),
                train_end=d.date.loc[fit].max(),
                **dict(zip(FACTORS, m.coef_[-len(FACTORS) :])),
            )
        )
    cols = [
        "expanded",
        "ret_fwd_10",
        "ret_fwd_20",
        "ret_5",
        "volatility20",
        "volume_ratio20",
        "avg_value20",
        "breadth_ma20",
    ]
    p = pred.merge(d[KEY + cols + FACTORS], on=KEY, how="left", validate="1:1").sort_values(KEY).reset_index(drop=True)
    if p.expanded.isna().any():
        raise ValueError("Unmatched evaluation folds")
    p["expanded_mix"] = p.groupby("date")[["expanded", "lightgbm", "lambdarank"]].rank(pct=True).mean(axis=1)
    # Diagnostic only. Remove the linear cross-sectional rank exposure to low volatility.
    p["low_vol_control"] = -p.volatility20
    z = p.groupby("date")[["downside", "low_vol_control"]].rank(pct=True)
    z = z - z.groupby(p.date).transform("mean")
    cov = (z.downside * z.low_vol_control).groupby(p.date).transform("sum")
    var = z.low_vol_control.pow(2).groupby(p.date).transform("sum")
    p["downside_residual"] = z.downside - z.low_vol_control * cov / var.where(var > 0)
    ic = pd.DataFrame(
        {
            n: daily_rank_ic(p, n, "ret_fwd_60")
            for n in FACTORS + ["low_vol_control", "downside_residual", "ridge", "expanded", "ensemble", "expanded_mix"]
        }
    )
    return p, pd.DataFrame(weights), ic


def meta_labels(p, model, calendar):
    """Out-of-time top 15. Only outcomes observed by the training close can enter the fit."""
    costs = settings(1)["costs"]
    side = costs["fee_per_side"] + costs["open_slippage"]
    d = p[KEY + ["ret_fwd_20", "breadth_ma20"]].copy()
    cols = ["ret_5", "volatility20", "volume_ratio20", "avg_value20"]
    d[cols] = p.groupby("date")[cols].rank(pct=True)
    d["votes"] = votes(p)
    d["dispersion"] = p.groupby("date")[["ridge", "lightgbm", "lambdarank"]].rank(pct=True).std(axis=1)
    d["rank"] = p.groupby("date")[model].rank(ascending=False, method="first")
    d = d[d["rank"] <= 15].copy()
    y = (1 + d.ret_fwd_20) * (1 - side - costs["sell_tax"]) / (1 + side) - 1
    d["hit"] = (y > 0).astype(float).where(y.notna())
    x = d[cols + ["votes", "dispersion", "rank", "breadth_ma20"]].fillna(0.5)
    ix = calendar.get_indexer(d.date)
    if (ix < 0).any():
        raise ValueError("Missing market dates")
    d["prob"] = np.nan
    folds = []
    for start in range(0, len(calendar), 21):
        cutoff = start - 21
        train = (ix <= cutoff) & (ix > cutoff - 504) & d.hit.notna()
        test = (ix >= start) & (ix < start + 21)
        if d.loc[train, "date"].nunique() < 126 or not test.any():
            continue
        target = d.loc[train, "hit"]
        prior = float(target.mean())
        if target.nunique() > 1:
            clf = make_pipeline(StandardScaler(), LogisticRegression(C=0.05, max_iter=300))
            clf.fit(x.loc[train], target)
            d.loc[test, "prob"] = clf.predict_proba(x.loc[test])[:, 1]
        else:
            d.loc[test, "prob"] = prior
        d.loc[test, "prior"] = prior
        folds.append(
            dict(
                start=calendar[start],
                last_signal=d.date[train].max(),
                last_exit=calendar[ix[train].max() + 21],
                n=int(train.sum()),
                prior=prior,
            )
        )
    if not folds:
        raise ValueError("Insufficient history for meta-labels")
    return d.dropna(subset=["prob"])[KEY + ["prob", "prior", "hit"]], pd.DataFrame(folds)
