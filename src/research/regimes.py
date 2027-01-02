"""P33. Two-state zero-mean Gaussian HMM on VN30 daily returns, filtered in real time."""

import numpy as np
import pandas as pd


def emission(r, variance):
    return np.exp(np.maximum(-0.5 * np.square(r) / variance, -600)) / np.sqrt(variance)


def filtering(x, transition, var):
    likelihood = emission(x[:, None], var)
    alpha = np.empty_like(likelihood)
    prior = np.array([0.5, 0.5])
    for i, density in enumerate(likelihood):
        v = prior * density
        alpha[i] = v / v.sum()
        prior = alpha[i] @ transition
    return alpha, likelihood


def fit_hmm(x, steps=15):
    if not np.isfinite(x).all() or len(x) < 60:
        raise ValueError("Need finite return history")
    var = np.maximum(np.var(x) * np.array([0.4, 2.5]), 1.0e-8)
    transition = np.array([[0.96, 0.04], [0.08, 0.92]])
    for _ in range(steps):
        alpha, likelihood = filtering(x, transition, var)
        beta = np.ones_like(alpha)
        for i in range(len(x) - 2, -1, -1):
            v = transition @ (likelihood[i + 1] * beta[i + 1])
            beta[i] = v / v.sum()
        post = alpha * beta
        post /= post.sum(axis=1, keepdims=True)
        xi = alpha[:-1, :, None] * transition[None, :, :] * (likelihood[1:] * beta[1:])[:, None, :]
        counts = (xi / xi.sum(axis=(1, 2), keepdims=True)).sum(axis=0) + 0.5
        transition = counts / counts.sum(axis=1, keepdims=True)
        var = np.maximum((post.T @ np.square(x)) / np.maximum(post.sum(axis=0), 1e-12), 1.0e-8)
    return transition, var, filtering(x, transition, var)[0][-1]


def regimes(prices, start, window=504, refit=63):
    r = prices.pct_change(fill_method=None).iloc[1:]
    first = r.index.get_loc(start)
    if first < window:
        raise ValueError("Need pre-evaluation VN30 returns")
    rows = []
    for i in range(first, len(r)):
        if (i - first) % refit == 0:
            transition, var, posterior = fit_hmm(r.iloc[i - window : i].to_numpy())
            trained = r.index[i - 1]
        v = (posterior @ transition) * emission(r.iloc[i], var)
        posterior = v / v.sum()
        high = float(posterior[np.argmax(var)])
        rows.append(
            dict(
                date=r.index[i],
                trained=trained,
                high=high,
                allow=high < 0.7,
                low_vol=np.sqrt(250 * var.min()),
                high_vol=np.sqrt(250 * var.max()),
            )
        )
    return pd.DataFrame(rows).set_index("date")
