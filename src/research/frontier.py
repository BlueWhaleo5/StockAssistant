"""P29–P34 benchmark suite. All comparisons use P24 precommitted orders."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.research.attribution import attribution
from src.research.execution import Rule, ranks_for, replay, tape
from src.research.holding import STYLES, ExitPolicy, edge_table
from src.research.lab_models import forecast
from src.research.regimes import regimes
from src.research.restarts import restarts
from src.research.robustness import bootstrap, fingerprint, panel, protocol
from src.research.signals import augment, meta_labels

FULL = (*STYLES, "alpha", "hmm")
SHORT = ("matched", "eligible", "meta", "integrated")


def paths(returns, block, reps=2000, horizon=250):
    """Circular block sampling. All portfolios sharing dates receive the same shocks."""
    n = len(returns)
    if block < 1 or block > n or not np.isfinite(returns).all() or np.min(returns) <= -1:
        raise ValueError("Invalid return series or block")
    rng = np.random.default_rng(3400 + block)
    starts = rng.integers(0, n, (reps, (horizon + block - 1) // block))
    ix = (starts[:, :, None] + np.arange(block)).reshape(reps, -1)[:, :horizon] % n
    wealth = np.cumprod(1 + np.asarray(returns)[ix], axis=1)
    drawdown = 1 - wealth / np.maximum(1, np.maximum.accumulate(wealth, axis=1))
    return wealth[:, -1] - 1, drawdown.max(axis=1)


def uncertainty(nav, out):
    tests = []
    mc = []
    for names in [FULL, SHORT]:
        controls = {}
        for k in (1, 5):
            keys = [f"{n}_k{k}" for n in names]
            rets = nav[keys].dropna().pct_change().dropna()
            for key in keys[1:]:
                controls[key] = rets[key] - rets[keys[0]]
            if names == SHORT:
                controls[f"meta_vs_eligible_k{k}"] = rets[f"meta_k{k}"] - rets[f"eligible_k{k}"]
            for block in (20, 60):
                for key in keys:
                    r, dd = paths(rets[key].to_numpy(), block)
                    mc.append(
                        dict(
                            strategy=key,
                            block=block,
                            paths=len(r),
                            sessions=250,
                            loss=(r < 0).mean(),
                            below20=(r < -0.2).mean(),
                            draw20=(dd >= 0.2).mean(),
                            q05=np.quantile(r, 0.05),
                            q50=np.median(r),
                            q95=np.quantile(r, 0.95),
                            dd95=np.quantile(dd, 0.95),
                        )
                    )
        delta = pd.DataFrame(controls).dropna()
        for block in (20, 60, 120):
            t = bootstrap(delta, block).assign(reference=names[0])
            compare = t.strategy.str.startswith("meta_vs_eligible")
            t.loc[compare, "reference"] = "eligible"
            t.loc[compare, "strategy"] = t.loc[compare, "strategy"].str.replace("meta_vs_eligible", "meta")
            tests.append(t)
    pd.concat(tests).to_csv(out / "paired.csv", index=False)
    pd.DataFrame(mc).to_csv(out / "monte_carlo.csv", index=False)


def trading_stats(market, jour, tx):
    clock = {str(d.date()): i for i, d in enumerate(market.index)}
    ages = []
    relative_fees = turnover = 0.0
    for fill in tx:
        i = clock[fill["date"]]
        previous = jour[i - 1]["nav"]
        relative_fees += fill["fees"] / previous
        turnover += fill["value"] / previous
        if fill["side"] == "sell":
            ages.append(i - clock[fill["entry_date"]])
    annual = 250 / (len(jour) - 1)
    return dict(
        cost_rate=relative_fees * annual,
        turnover=turnover * annual,
        median_hold=np.median(ages) if ages else np.nan,
        mean_hold=np.mean(ages) if ages else np.nan,
        exits=len(ages),
    )


def simulate(frame, bars, pred, reference, out):
    if (out / "summary.json").exists():
        raise ValueError("Use a new output directory")
    out.mkdir(exist_ok=True, parents=True)
    p, weights, ic = augment(frame, bars, pred)
    weights.to_csv(out / "alpha_weights.csv", index=False)
    ic.to_csv(out / "factor_ic.csv")
    bootstrap(ic.dropna(), 60).to_csv(out / "factor_tests.csv", index=False)
    market, quotes = tape(bars, p.date.min())
    history = bars.drop_duplicates("date").set_index("date").vn30.sort_index()
    hmm = regimes(history, market.index[0])
    hmm.assign(overlay=market.active).to_csv(out / "regimes.csv")
    ref = pd.read_csv(reference / "nav.csv", index_col=0, parse_dates=True)
    if not np.array_equal(ref.index, market.index):
        raise ValueError("Different P24 dates")
    curves = {}
    metrics = []
    orders = []
    txs = []
    journal = []
    attr = []
    friction = []
    scores = []
    folds = []
    errors = {}
    for k, base, extra in [(1, "ridge", "expanded"), (5, "ensemble", "expanded_mix")]:
        ranks = {}
        edges = {}
        probability = {}
        for score in (base, extra):
            ranks[score] = ranks_for(p, score)
            e = edge_table(p, score, k, market.index)
            edges[score] = dict(zip(e.index, e.to_numpy()))
            meta, f = meta_labels(p, score, market.index)
            probability[score] = meta
            folds.append(f.assign(model=score))
            known = meta.dropna()
            accepted = known.prob >= 0.50
            scores.append(
                dict(
                    model=score,
                    n=len(known),
                    days=known.date.nunique(),
                    forecast=known.prob.mean(),
                    observed=known.hit.mean(),
                    accepted=accepted.mean(),
                    accepted_hit=known.hit[accepted].mean(),
                    rejected_hit=known.hit[~accepted].mean(),
                    brier=((known.prob - known.hit) ** 2).mean(),
                    prior_brier=((known.prior - known.hit) ** 2).mean(),
                )
            )
        origin = max(d.date.min() for d in probability.values())
        for name in (*FULL, *SHORT):
            score = extra if name in ("alpha", "integrated") else base
            style = "adaptive_cost" if name == "integrated" else name if name in STYLES else "commit"
            m = market.loc[origin:] if name in SHORT else market
            allowed = None
            if name in ("eligible", "meta", "integrated"):
                candidates = probability[score]
                if name != "eligible":
                    candidates = candidates[candidates.prob >= 0.50]
                allowed = candidates.groupby("date").symbol.agg(set).to_dict()
            if name in ("hmm", "integrated"):
                ok = hmm.index[hmm.allow]
                allowed = (
                    {d: set(ranks[score][d]) for d in ok} if allowed is None else {d: allowed.get(d, set()) for d in ok}
                )
            key = f"{name}_k{k}"
            for bps in (0, 10, 20, 40):
                rule = Rule(extra_bps=bps, gate="only" if allowed is not None else "")
                policy = ExitPolicy(style, k, edges[score], bps)
                stats, nav, j, tx, a, book = replay(k, rule, m, quotes, ranks[score], allowed, exit_policy=policy)
                if name == "commit" and bps in (0, 20):
                    col = ("commit" if not bps else "cost") + f"_k{k}"
                    err = float(np.max(np.abs(nav.to_numpy() - ref[col].to_numpy())))
                    if not np.isfinite(err) or err > 1e-8:
                        raise ValueError("Reference NAV changed")
                    errors[col] = err
                record = dict(
                    strategy=key,
                    start=str(m.index.min().date()),
                    sessions=len(nav),
                    bps=bps,
                    **stats,
                    **trading_stats(m, j, tx),
                    checks=policy.evaluated,
                    deferred=policy.saved,
                )
                friction.append(record)
                if bps:
                    continue
                metrics.append(record)
                curves[key] = nav
                attr.append(attribution(tx, book).assign(strategy=key))
                orders.extend(dict(strategy=key, **r) for r in a)
                txs.extend(dict(strategy=key, **r) for r in tx)
                journal.extend(dict(strategy=key, **r) for r in j)
        print("Completed", base, flush=True)
    nav = pd.DataFrame(curves)
    for name in ["vn30", "vnindex"]:
        nav[name] = market[name] / market[name].iloc[0]
    nav.to_csv(out / "nav.csv")
    annual = []
    for name in nav:
        d = nav[name].dropna().pct_change().dropna()
        for y, g in d.groupby(d.index.year):
            annual.append(dict(strategy=name, year=y, sessions=len(g), total_return=(1 + g).prod() - 1))
    for n, data in [
        ("annual", annual),
        ("results", metrics),
        ("stress", friction),
        ("orders", orders),
        ("fills", txs),
        ("journal", journal),
        ("meta", scores),
    ]:
        pd.DataFrame(data).to_csv(out / f"{n}.csv", index=False)
    pd.concat(attr).to_csv(out / "attribution.csv", index=False)
    pd.concat(folds).to_csv(out / "meta_folds.csv", index=False)
    uncertainty(nav, out)
    restart_count = restarts(p, market, quotes, out)
    info = dict(
        restarts=restart_count,
        start=str(nav.index.min().date()),
        end=str(nav.index.max().date()),
        sessions=len(nav),
        configs=len(curves),
        executions=len(friction),
        fills=len(txs),
        source="PROXY",
        max_error=errors,
        high_risk=int((~hmm.allow).sum()),
        filtered_active=int((~hmm.allow & market.active).sum()),
    )
    (out / "summary.json").write_text(json.dumps(info, indent=2))
    print(info)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--reference", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    cfg = protocol()
    frame, bars = panel(args.data, cfg["train_cutoff"])
    if fingerprint(frame) != cfg["history_fingerprint"]:
        raise ValueError("Development snapshot mismatch")
    pred, _ = forecast(frame, 60, 3, cfg["seeds"], 5)
    simulate(frame, bars, pred, args.reference, args.output)


if __name__ == "__main__":
    main()
