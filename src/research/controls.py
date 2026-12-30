"""P37 cross-sectional residuals, P38 causal model choice and P39 downside controls."""

import numpy as np
import pandas as pd

from src.research.execution import KEY

EXPOSURES = ["beta", "volatility20", "ret_20", "avg_value20"]
MODELS = ["ridge", "ensemble", "relative", "beat"]


def neutralize(p, frame, bars, idx):
    prices = bars.pivot(index="date", columns="symbol", values="close").sort_index()
    prices = prices.where(bars.pivot(index="date", columns="symbol", values="volume") > 0)
    rtn = prices.pct_change(fill_method=None)
    bench = idx.close.pct_change(fill_method=None)
    covariance = rtn.rolling(126, min_periods=90).cov(bench)
    beta = covariance.div(bench.rolling(126, min_periods=90).var().replace(0, np.nan), axis=0)
    d = p.merge(frame[KEY + EXPOSURES[1:]], on=KEY, how="left", validate="1:1").reset_index(drop=True)
    d["beta"] = beta.to_numpy()[beta.index.get_indexer(d.date), beta.columns.get_indexer(d.symbol)]
    return residualize(d)


def residualize(d):
    df = d.copy().reset_index(drop=True)
    ranked = df.groupby("date")[EXPOSURES + MODELS[:2]].rank(pct=True).fillna(0.5)
    z = ranked - ranked.groupby(df.date).transform("mean")
    x = z[EXPOSURES].to_numpy()
    y = z[MODELS[:2]].to_numpy()
    residual = np.empty_like(y)
    checks = []
    for day, ix in df.groupby("date").indices.items():
        a = x[ix]
        fit = np.linalg.lstsq(a, y[ix], rcond=1e-8)[0]
        residual[ix] = y[ix] - a @ fit
        checks.append(dict(date=day, max_dot=float(abs(a.T @ residual[ix]).max()), n=len(ix)))
    for n, model in enumerate(MODELS[:2]):
        df["neutral_" + model] = residual[:, n]
        df["half_" + model] = (y[:, n] + residual[:, n]) / 2
    return df, pd.DataFrame(checks)


def exposures(p, model):
    ranks = p.groupby("date")[EXPOSURES].rank(pct=True)
    top = p.groupby("date")[model].rank(method="first", ascending=False) <= 10
    drift = ranks - ranks.groupby(p.date).transform("mean")
    z = drift[top].groupby(p.date[top]).mean()
    z["top_beta"] = p.beta[top].groupby(p.date[top]).mean()
    return z.reset_index().assign(model=model)


def selector(p, calendar, base):
    """Choose once per 21 sessions, using matured OOS top-15 returns only."""
    names = [base] + [n for n in MODELS if n != base] + ["neutral_" + base]
    estimates = {}
    for name in names:
        top = p.groupby("date")[name].rank(ascending=False, method="first") <= 15
        estimates[name] = p.excess60[top].groupby(p.date[top]).mean().reindex(calendar)
    obs = pd.DataFrame(estimates).shift(61).rolling(252, min_periods=126).mean()
    rows = []
    chosen = base
    for i, date in enumerate(calendar):
        if i % 21 == 0:
            line = obs.iloc[i]
            if line.notna().all() and line.max() > line[chosen] + 0.005:
                chosen = line.idxmax()
            rows.append(
                dict(
                    date=date,
                    selected=chosen,
                    last_label_signal=calendar[i - 61] if i >= 61 else pd.NaT,
                    **line.to_dict(),
                )
            )
    versions = pd.DataFrame(rows).set_index("date")
    active = versions.selected.reindex(calendar).ffill()
    indices = pd.Index(names).get_indexer(p.date.map(active))
    if (indices < 0).any():
        raise ValueError("Unknown model or date")
    scores = p[names].to_numpy()[np.arange(len(p)), indices]
    return scores, versions.reset_index().assign(base=base)


def safety(idx):
    """At close, pause exposure after a drawdown or volatility shock. Hysteresis reduces churn."""
    draw = 1 - idx.close / idx.close.rolling(60).max()
    vol = idx.close.pct_change(fill_method=None).rolling(20).std() * np.sqrt(250)
    off = False
    paused = []
    for dd, sigma in zip(draw, vol):
        if dd >= 0.08 or sigma >= 0.25:
            off = True
        elif dd < 0.05 and sigma < 0.20:
            off = False
        paused.append(off)
    return pd.DataFrame(dict(draw60=draw, vol20=vol, paused=paused), index=idx.index)


def risk(daily):
    r = daily.net
    m = daily.market
    weak = m <= m.quantile(0.05)
    beta = r.cov(m) / m.var() if m.var() > 0 else np.nan
    drag = r - m
    return dict(
        beta=beta,
        market_intercept_annual=250 * (r.mean() - beta * m.mean()),
        es95=r.nsmallest(max(1, int(np.ceil(0.05 * len(r))))).mean(),
        market_tail=r[weak].mean(),
        market_tail_ref=m[weak].mean(),
        worst_day=r.min(),
        worst20=((1 + r).rolling(20).apply(np.prod, raw=True) - 1).min(),
        tracking_error=drag.std() * np.sqrt(250),
        information_ratio=drag.mean() / drag.std() * np.sqrt(250) if drag.std() > 0 else np.nan,
    )
