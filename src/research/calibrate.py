"""P23. Recalibrate the original P17 H60 event probabilities out of time."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from src.research.confidence import GAP, WINDOW, confidence
from src.research.robustness import bootstrap

METHODS = ["raw", "prior", "constant", "platt", "isotonic", "beta"]
EPS = 1e-6


def transform(train, y, test):
    x = np.clip(np.asarray(train, float), EPS, 1 - EPS)
    z = np.clip(np.asarray(test, float), EPS, 1 - EPS)
    base = float(np.mean(y))
    if base in (0, 1) or np.ptp(x) < EPS:
        return {n: np.full(len(z), base) for n in METHODS[2:]}
    platt = LogisticRegression(C=1, max_iter=500).fit(logit(x)[:, None], y)
    iso = IsotonicRegression(out_of_bounds="clip", increasing=True).fit(x, y)

    def design(p):
        return np.column_stack([np.log(p), -np.log1p(-p), np.ones(len(p))])

    a = design(x)

    def likelihood(w):
        score = a @ w
        loss = (np.logaddexp(0, score) - y * score).sum() + 0.5 * (w[:2] @ w[:2])
        grad = a.T @ (expit(score) - y)
        grad[:2] += w[:2]
        return loss, grad

    beta = minimize(
        likelihood, [1.0, 1.0, 0.0], method="L-BFGS-B", jac=True, bounds=[(0, None), (0, None), (None, None)]
    )
    if not beta.success:
        raise ValueError("Beta calibration did not converge")
    return dict(
        constant=np.full(len(z), base),
        platt=platt.predict_proba(logit(z)[:, None])[:, 1],
        isotonic=iso.predict(z),
        beta=expit(design(z) @ beta.x),
    )


def calibrate(pred, name, calendar):
    d = confidence(pred, name, calendar)
    d = d[d.agree & d.prob.notna()].rename(columns={"prob": "raw"}).copy()
    d[METHODS[2:]] = np.nan
    # Anchor blocks at first forecast, not the first row with a known label.
    ix = calendar.get_indexer(d.date)
    folds = []
    for start in range(calendar.get_loc(pred.date.min()), len(calendar), 21):
        end = start - GAP
        train = d.loc[(ix <= end) & (ix > end - WINDOW) & d.hit.notna()]
        test = d.loc[(ix >= start) & (ix < start + 21)]
        if test.empty or train.date.nunique() < 126:
            continue
        estimates = transform(train.raw, train.hit.to_numpy(), test.raw)
        for col, v in estimates.items():
            d.loc[test.index, col] = v
        folds.append(
            dict(
                start=calendar[start],
                last_input=train.date.max(),
                matured=calendar[calendar.get_loc(train.date.max()) + GAP],
                train_dates=train.date.nunique(),
                n=len(train),
                n_forecasts=len(test),
            )
        )
    return d.dropna(subset=METHODS), pd.DataFrame(folds)


def evaluate(d):
    data = d.dropna(subset=["hit", *METHODS]).copy()
    if data.empty:
        raise ValueError("No mature calibration cohort")
    daily = {}
    bins = []
    rows = []
    for name in METHODS:
        p = data[name].clip(EPS, 1 - EPS)
        hit = data.hit
        errors = (data[name] - hit) ** 2
        daily[name] = errors.groupby(data.date).mean()
        total = 0.0
        for bucket, g in data.groupby(np.minimum((data[name] * 10).astype(int), 9)):
            avg = g[name].mean()
            actual = g.hit.mean()
            total += abs(avg - actual) * len(g)
            bins.append(dict(method=name, lower=bucket / 10, n=len(g), forecast=avg, observed=actual))
        rows.append(
            dict(
                method=name,
                n=len(data),
                dates=data.date.nunique(),
                forecast=p.mean(),
                observed=hit.mean(),
                brier=errors.mean(),
                log_loss=-(hit * np.log(p) + (1 - hit) * np.log1p(-p)).mean(),
                ece=total / len(data),
                coverage=(p >= 0.5).mean(),
            )
        )
    losses = pd.DataFrame(daily)
    diff = losses.drop(columns="raw").sub(losses.raw, axis=0)
    tests = pd.concat([bootstrap(diff, b) for b in (20, 60)], ignore_index=True) if len(diff) >= 60 else pd.DataFrame()
    return pd.DataFrame(rows), pd.DataFrame(bins), tests


def gates(d):
    return {name: d if name == "matched" else d[d[name] >= 0.5] for name in ["matched", *METHODS]}
