"""Pre-registered short holdout, development ablations and multiple testing diagnostics."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import rankdata

from src.config import ROOT
from src.models.train import walk_forward_splits
from src.research.history import enrich, history
from src.research.lab import simulate
from src.research.lab_data import KEY, prepare
from src.research.lab_models import design, forecast, tree_parameters

LOCK = "759332a4250dae10fb416dd4c742cf6d8edf9478259a81087ab47747909eff59"
EXCLUDE = {"full": [], "no_flow": ["fnet_20", "order_imb_5"], "no_net": ["fnet_20"], "no_orders": ["order_imb_5"]}


def protocol():
    raw = (ROOT / "config/holdout.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != LOCK:
        raise ValueError("Holdout protocol has changed")
    return json.loads(raw)


def cache_directory(root, d, x, y):
    """Identify an experiment by its actual design, training targets and implementation."""
    key = hashlib.sha256(LOCK.encode())
    for data in (d[[*KEY, "ret_fwd_10"]], x, y):
        key.update(pd.util.hash_pandas_object(data, index=False).values.tobytes())
    key.update(json.dumps([list(x), tree_parameters(1), lgb.__version__, pd.__version__]).encode())
    for module in ("robustness.py", "lab_models.py", "../models/train.py"):
        key.update((Path(__file__).parent / module).read_bytes().replace(b"\r\n", b"\n"))
    folder = root / key.hexdigest()
    folder.mkdir(exist_ok=True, parents=True)
    return folder


def save_fold(path, frame):
    payload = frame.to_parquet(index=False)
    partial = path.with_suffix(".part")
    partial.write_bytes(payload)
    partial.replace(path)
    path.with_suffix(".sha256").write_text(hashlib.sha256(payload).hexdigest())


def load_fold(path, expected):
    checksum = path.with_suffix(".sha256")
    if not path.is_file() or not checksum.is_file():
        return None
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum.read_text():
        return None
    cached = pd.read_parquet(path)
    if not cached[KEY].reset_index(drop=True).equals(expected[KEY].reset_index(drop=True)):
        return None
    return cached


def seed_scores(frame, workers=2, cache=None):
    """Fixed folds and model parameters. Four feature sets share the first two seeds."""
    d = frame.sort_values(KEY).reset_index(drop=True)
    x, y, _ = design(d, 10)
    results = []
    folder = cache_directory(cache, d, x, y) if cache is not None else None
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for train, test in walk_forward_splits(d.date, 3, 6, 6, gap=11):
            fit = train[y.loc[train].notna()]
            out = d.loc[test, [*KEY, "ret_fwd_10"]].copy()
            if folder is not None:
                path = folder / f"fold-{len(results):02}.parquet"
                cached = load_fold(path, out)
                if cached is not None:
                    results.append(cached)
                    continue
            for variant, remove in EXCLUDE.items():
                a = x.loc[fit].drop(columns=remove)
                b = x.loc[test].drop(columns=remove)
                target = y.loc[fit]
                seeds = range(1, 11) if variant == "full" else (1, 2)

                def predict(seed, a=a, b=b, target=target):
                    model = lgb.LGBMRegressor(**tree_parameters(seed))
                    return model.fit(a, target).predict(b)

                for seed, scores in zip(seeds, pool.map(predict, seeds)):
                    out[f"{variant}_{seed}"] = scores
            if folder is not None:
                save_fold(path, out)
            print("H10", out.date.min().date(), flush=True)
            results.append(out)
    return pd.concat(results, ignore_index=True)


def market_inputs(bars, start):
    bars = bars.sort_values(KEY)
    market = bars.drop_duplicates("date").set_index("date")[["vn30", "vnindex"]]
    quotes = {d: {r.symbol: r for r in g.itertuples()} for d, g in bars[bars.date >= start].groupby("date")}
    return market, quotes


def settings(k):
    cfg = protocol()
    return dict(k=k, capital=k * cfg["capital_per_slot"], costs=cfg["costs"], rebalance=cfg["rebalance"])


def ablate(p, bars, out):
    market, quotes = market_inputs(bars, p.date.min())
    rows = []
    curves = {}
    for key in EXCLUDE:
        p[key + "_pair"] = p[[key + "_1", key + "_2"]].mean(axis=1)
    p["full_ten"] = p[[f"full_{i}" for i in range(1, 11)]].mean(axis=1)
    for name in p.columns[3:]:
        view = p[[*KEY, "ret_fwd_10", name]]
        for k in (1, 5):
            stats, eq, _ = simulate(view, name, 10, settings(k), market, quotes, None)
            rows.append(dict(model=name, k=k, **stats))
            curves[f"{name}_k{k}"] = eq / eq.iloc[0]
    pd.DataFrame(rows).to_csv(out / "ablation.csv", index=False)
    pd.DataFrame(curves).to_csv(out / "ablation_nav.csv")


def pbo(returns, parts=10):
    """Combinatorially symmetric cross-validation of the chosen Sharpe leader."""
    a = returns.to_numpy(float)
    if parts < 2 or parts % 2 or len(a) < 2 * parts or a.shape[1] < 2 or not np.isfinite(a).all():
        raise ValueError("Invalid CSCV sample")
    chunks = np.array_split(a, parts)

    def sharpe(x):
        sd = x.std(axis=0, ddof=1)
        return np.divide(x.mean(axis=0), sd, out=np.zeros_like(sd), where=sd > 1e-12)

    ranks = []
    for sel in combinations(range(parts), parts // 2):
        ins = sharpe(np.vstack([chunks[i] for i in sel]))
        oos = sharpe(np.vstack([chunks[i] for i in range(parts) if i not in sel]))
        ranks.append(rankdata(oos)[np.argmax(ins)] / (a.shape[1] + 1))
    return dict(parts=parts, trials=len(ranks), strategies=a.shape[1], pbo=float(np.mean(np.array(ranks) <= 0.5)))


def bootstrap(excess, block=20, reps=2000):
    """Paired circular block resampling, simultaneous bands using a centered maximum."""
    values = excess.to_numpy(float)
    n = len(values)
    if not 1 <= block <= n or not np.isfinite(values).all():
        raise ValueError("Invalid bootstrap sample")
    rng = np.random.default_rng(2026)
    draws = np.empty((reps, values.shape[1]))
    for i in range(0, reps, 100):
        count = min(100, reps - i)
        starts = rng.integers(0, n, (count, (n + block - 1) // block))
        ix = (starts[:, :, None] + np.arange(block)).reshape(count, -1)[:, :n] % n
        weights = np.zeros((count, n))
        np.add.at(weights, (np.arange(count)[:, None], ix), 1)
        draws[i : i + count] = weights @ values / n
    mean = values.mean(axis=0)
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0)
    radius = np.quantile(abs(draws - mean).max(axis=1), 0.95)
    return pd.DataFrame(
        dict(
            strategy=excess.columns,
            block=block,
            daily=mean,
            lo=lo,
            hi=hi,
            joint_lo=mean - radius,
            joint_hi=mean + radius,
        )
    )


def regime(index):
    """Close information only, shifted to classify the next return."""
    vol = index.pct_change().rolling(20).std() * np.sqrt(250)
    trend = index.rolling(50).mean() / index.rolling(200).mean() - 1
    s = np.select([vol >= 0.25, trend > 0.03, trend < -0.03], ["volatile", "up", "down"], default="flat")
    return pd.Series(s, index=index.index).where(trend.notna()).shift()


def diagnostics(nav, market, out):
    if (
        not nav.index.is_unique
        or not nav.index.is_monotonic_increasing
        or nav.index.max() > pd.Timestamp(protocol()["train_cutoff"])
    ):
        raise ValueError("Development dates")
    ref = market.vn30.reindex(nav.index)
    if not np.allclose(nav.vn30, ref / ref.iloc[0]):
        raise ValueError("Benchmark mismatch")
    returns = nav.pct_change(fill_method=None).iloc[1:]
    models = returns.drop(columns=["vn30", "vnindex"]).filter(regex="^(?!random_)")
    groups = {k: models.filter(regex=f"_k{k}(_opt)?$") for k in (1, 5)}
    trials = [dict(k=k, **pbo(g, m)) for k, g in groups.items() for m in (8, 10, 12)]
    pd.DataFrame(trials).to_csv(out / "pbo.csv", index=False)
    excess = models.sub(returns.vn30, axis=0)
    pd.concat([bootstrap(excess, b) for b in (20, 60)]).to_csv(out / "bootstrap.csv", index=False)
    states = regime(market.vn30).reindex(returns.index)
    if states.isna().any():
        raise ValueError("Regime warmup")
    rows = []
    for key, g in returns.groupby(states):
        for name, r in g.items():
            rows.append(
                dict(
                    state=key,
                    strategy=name,
                    n=len(r),
                    total=(1 + r).prod() - 1,
                    daily=r.mean(),
                    daily_excess=(r - g.vn30).mean(),
                    volatility=r.std() * np.sqrt(250),
                )
            )
    pd.DataFrame(rows).to_csv(out / "regime.csv", index=False)


def locked_split(dev, extended, cfg):
    """Use only the original development labels. Test labels are discarded."""
    cutoff = pd.Timestamp(cfg["train_cutoff"])
    h = cfg["horizon"]
    if dev.date.max() != cutoff or extended.date.max() > pd.Timestamp(cfg["test_end"]):
        raise ValueError("Wrong data window")
    train = dev[(dev.date >= cutoff - pd.DateOffset(years=cfg["train_years"])) & (dev.date < cutoff)].copy()
    tail = extended[extended.date >= cutoff].copy()
    if (
        tail.date.nunique() < 2
        or tail.date.min() != cutoff
        or tail.loc[tail.date > cutoff, "date"].min() != pd.Timestamp(cfg["test_start"])
    ):
        raise ValueError("Incomplete start of holdout")
    ret = f"ret_fwd_{h}"
    tail[ret] = np.nan
    last = dev.date.drop_duplicates().sort_values().iloc[-(h + 2)]
    train.loc[train.date > last, ret] = np.nan
    d = pd.concat([train, tail], ignore_index=True).sort_values(KEY).reset_index(drop=True)
    if d.duplicated(KEY).any():
        raise ValueError("Duplicate holdout key")
    return d, [(d.index[d.date < cutoff], d.index[d.date >= cutoff])]


def closed_positions(orders):
    lots = {}
    count = 0
    for t in orders:
        sym = t["symbol"]
        lots[sym] = lots.get(sym, 0) + t["shares"] * (1 if t["side"] == "buy" else -1)
        if lots[sym] < 0:
            raise ValueError("Negative inventory")
        count += int(lots[sym] == 0)
    return count


def holdout(dev, extended, bars, out):
    cfg = protocol()
    cutoff = pd.Timestamp(cfg["train_cutoff"])
    d, splits = locked_split(dev, extended, cfg)
    h = cfg["horizon"]
    pred, folds = forecast(d, h, cfg["train_years"], cfg["seeds"], cfg["ranker_k"], splits=splits)
    market, quotes = market_inputs(bars, cutoff)
    ref = market.vn30.loc[cutoff:]
    if ref.index[-1] != pred.date.max() or len(ref) < 2:
        raise ValueError("Missing terminal signals or benchmark")
    nav = {"vn30": ref / ref.iloc[0]}
    fills = []
    rows = []
    for key, name in cfg["models"].items():
        k = int(key)
        stats, eq, orders = simulate(pred, name, h, settings(k), market, quotes, None)
        label = f"{name}_h{h}_k{k}"
        nav[label] = eq / eq.iloc[0]
        fills.extend(dict(strategy=label, **t) for t in orders)
        closed = closed_positions(orders)
        enough = len(ref) - 1 >= 60 and closed >= 10
        beats = stats["total_return"] > max(0, nav["vn30"].iloc[-1] - 1) and stats["max_drawdown"] <= 0.1
        rows.append(
            dict(
                strategy=label,
                start=ref.index[1],
                end=ref.index[-1],
                sessions=len(ref) - 1,
                train_end=folds[0]["train_end"],
                closed=closed,
                benchmark=nav["vn30"].iloc[-1] - 1,
                verdict=("pass" if beats else "fail") if enough else "inconclusive",
                **{c: v for c, v in stats.items() if c not in ("cagr", "sharpe")},
            )
        )
    pd.DataFrame(rows).to_csv(out / "holdout.csv", index=False)
    pd.DataFrame(nav).to_csv(out / "holdout_nav.csv")
    pd.DataFrame(
        fills,
        columns=["strategy", "date", "symbol", "side", "shares", "price", "fees", "value", "entry_date", "net_return"],
    ).to_csv(out / "holdout_orders.csv", index=False)
    (out / "protocol.json").write_text(json.dumps(dict(**cfg, sha256=LOCK), indent=2))


def lot_risk(book, nav, bars, past, costs):
    """Size new positions in round lots under an inverse-volatility risk budget."""
    held = set(book.positions) - set(book.to_sell)
    slots = book.k - len(held)
    available = nav - sum(book.positions[s]["last_price"] * book.positions[s]["shares"] * 1000 for s in held)
    if not book.to_buy or slots <= 0 or available <= 0:
        return {}
    cap = nav * (1 if book.k == 1 else 0.30)
    # Reserve 3% for overnight moves. The book enforces actual funding and capacity.
    unit = book.lot_size * 1000 * (1 + costs["fee_per_side"] + costs["open_slippage"]) * 1.03
    risk = past.reindex(columns=book.to_buy).std() * np.sqrt(250)
    risk = risk.where(past.reindex(columns=book.to_buy).count() >= 30).clip(lower=0.10)
    lots = {}
    for sym in book.to_buy:
        if sym not in bars or not np.isfinite(risk[sym]):
            continue
        lot = bars[sym].close * unit
        if 0 < lot <= min(cap, available - sum(lots.values())):
            lots[sym] = lot
        if len(lots) == slots:
            break
    if not lots:
        return {}
    inv = 1 / risk.loc[list(lots)]
    target = (inv / inv.sum() * available).clip(upper=cap)
    if book.k == 1:
        target = target.clip(upper=nav * 0.25 / risk[inv.index[0]])
    # Greedy improvement of squared deviation from the risk target, with cash allowed.
    budgets = {s: 0.0 for s in lots}
    while True:
        left = available - sum(budgets.values())
        gain = {
            s: lot * (2 * (target[s] - budgets[s]) - lot)
            for s, lot in lots.items()
            if lot <= left and budgets[s] + lot <= cap
        }
        if not gain or max(gain.values()) <= 0:
            return {s: v for s, v in budgets.items() if v > 0}
        best = max(gain, key=gain.get)
        budgets[best] += lots[best]


def allocation(frame, bars, pred, out):
    market, quotes = market_inputs(bars, pred.date.min())
    hist = frame.pivot(index="date", columns="symbol", values="ret_1").reindex(market.index)
    rows = []
    curves = {}
    for key, name in protocol()["models"].items():
        k = int(key)
        for mult in (1, 2):
            cfg = settings(k)
            cfg["costs"]["open_slippage"] *= mult
            for method in ("equal", "risk_lots"):
                stats, eq, _ = simulate(
                    pred, name, 60, cfg, market, quotes, hist, budget_rule=lot_risk if method == "risk_lots" else None
                )
                rows.append(dict(model=name, k=k, slippage_multiple=mult, method=method, **stats))
                curves[f"{name}_h60_k{k}_{method}_{mult}"] = eq / eq.iloc[0]
    pd.DataFrame(rows).to_csv(out / "allocation.csv", index=False)
    pd.DataFrame(curves).to_csv(out / "allocation_nav.csv")


def panel(root, end):
    raw = history(root, end)
    frame, bars, _ = prepare(raw, [5, 10, 20, 60], protocol()["min_value"], proxy=True)
    return enrich(frame, bars, root), bars


def fingerprint(frame):
    # Canonicalize NaN payloads via the same Parquet round trip as the validation run.
    import io

    canonical = pd.read_parquet(io.BytesIO(frame.to_parquet(index=False)))
    return hashlib.sha256(pd.util.hash_pandas_object(canonical, index=False).values.tobytes()).hexdigest()


def signal_stability(p, out):
    """Top-pick agreement across single seeds and predictive quality before execution."""
    from src.research.analysis import daily_rank_ic

    scores = p.copy()
    for key in EXCLUDE:
        scores[key + "_pair"] = scores[[key + "_1", key + "_2"]].mean(axis=1)
    names = [f"full_{i}" for i in range(1, 11)]
    scores["full_ten"] = scores[names].mean(axis=1)
    tops = {}
    quality = []
    for name in scores.columns[3:]:
        top = scores.loc[scores.groupby("date")[name].idxmax()].set_index("date")
        tops[name] = top.symbol
        ic = daily_rank_ic(scores, name, "ret_fwd_10")
        quality.append(
            dict(model=name, rank_ic=ic.mean(), top_mean=top.ret_fwd_10.mean(), known=top.ret_fwd_10.count())
        )
    matrix = pd.DataFrame(tops)
    for row in quality:
        name = row["model"]
        peers = [n for n in names if n != name]
        row["agreement_vs_seeds"] = matrix[peers].eq(matrix[name], axis=0).to_numpy().mean()
        row["agreement_vs_pair"] = (matrix[name] == matrix.full_pair).mean()
    pd.DataFrame(quality).to_csv(out / "signals.csv", index=False)


def verify_replay(nav, out):
    comparisons = {}
    for filename, pairs in [
        ("ablation_nav.csv", [(f"full_pair_k{k}", f"lightgbm_h10_k{k}") for k in (1, 5)]),
        (
            "allocation_nav.csv",
            [(f"{name}_h60_k{k}_equal_1", f"{name}_h60_k{k}") for k, name in protocol()["models"].items()],
        ),
    ]:
        reconstructed = pd.read_csv(out / filename, index_col=0, parse_dates=True)
        for a, b in pairs:
            if not reconstructed.index.equals(nav.index) or not np.allclose(
                reconstructed[a], nav[b], rtol=1e-7, atol=1e-9
            ):
                raise ValueError(f"Replay mismatch {b}")
            comparisons[b] = float((reconstructed[a] - nav[b]).abs().max())
    (out / "replay.json").write_text(json.dumps(comparisons, indent=2))


def gate_audit(dev, extended, bars, out):
    from src.features.build import FEATURES
    from src.research.factors import FACTOR_NAMES
    from src.research.lab_data import SLOW

    cutoff = pd.Timestamp(protocol()["train_cutoff"])
    fields = [*FEATURES, *FACTOR_NAMES, *SLOW, "fnet_20", "order_imb_5"]
    first = dev.set_index(KEY)[fields].sort_index()
    second = extended[extended.date <= cutoff].set_index(KEY)[fields].sort_index()
    if not first.index.equals(second.index) or not np.allclose(first, second, equal_nan=True):
        raise ValueError("Development features changed when extending history")
    index = bars.drop_duplicates("date").set_index("date").vn30.sort_index()
    m = pd.DataFrame({"vn30": index, "ma200": index.rolling(200).mean()}).loc[cutoff:]
    m["signal"] = m.vn30 > m.ma200
    m.to_csv(out / "holdout_gate.csv")


def main():
    from src.research.bridge import attribution, snapshot_experiments

    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--cache", type=Path, default=Path("reports/.h10-cache"))
    args = parser.parse_args()
    cfg = protocol()
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    meta = json.loads((args.validation / "validation.json").read_text())
    dev, bars = panel(args.data, cfg["train_cutoff"])
    if meta["fingerprint"] != cfg["history_fingerprint"] or fingerprint(dev) != meta["fingerprint"]:
        raise ValueError("Development snapshot mismatch")
    nav = pd.read_csv(args.validation / "nav.csv", index_col=0, parse_dates=True)
    market = bars.drop_duplicates("date").set_index("date")[["vn30", "vnindex"]]
    diagnostics(nav, market, out)
    scores = seed_scores(dev, args.workers, args.cache)
    signal_stability(scores, out)
    ablate(scores, bars, out)
    del scores
    p, _ = forecast(dev, 60, 3, cfg["seeds"], 5)
    allocation(dev, bars, p, out)
    verify_replay(nav, out)
    del bars, p
    snapshot_experiments(args.data, out)
    attribution(out)
    ext, bars = panel(args.data, cfg["test_end"])
    gate_audit(dev, ext, bars, out)
    holdout(dev, ext, bars, out)
    (out / "complete.json").write_text(json.dumps({"protocol": LOCK}))


if __name__ == "__main__":
    main()
