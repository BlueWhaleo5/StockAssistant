"""P35–P39 HOSE research runner on the historical development window."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.research.analysis import daily_rank_ic
from src.research.attribution import attribution as by_stock
from src.research.capital_checks import capital_checks, starts, trace_lots
from src.research.controls import exposures, neutralize, risk, safety, selector
from src.research.execution import Rule, ranks_for, replay, tape
from src.research.frontier import trading_stats
from src.research.lab_models import forecast
from src.research.relative import align_index, attribution, relative_models
from src.research.robustness import bootstrap, fingerprint, panel, protocol
from src.research.small_capital import LotPlanner


def policies(base):
    return {
        "commit": (base, None),
        "absolute": ("absolute", None),
        "relative": ("relative", None),
        "beat": ("beat", None),
        "wide": (base, "wide"),
        "fit": (base, "fit"),
        "unit": (base, "unit"),
        "relative_fit": ("relative", "fit"),
        "beat_fit": ("beat", "fit"),
        "half": ("half_" + base, None),
        "neutral": ("neutral_" + base, None),
        "dynamic": ("dynamic_" + base, None),
        "guard": (base, None),
        "guard_fit": (base, "fit"),
        "combined": ("dynamic_" + base, "fit"),
    }


def prepare_scores(frame, bars, pred, idx, out):
    p, folds = relative_models(frame, pred, idx)
    p, checks = neutralize(p, frame, bars, idx)
    calendar = pd.DatetimeIndex(p.date.unique()).sort_values()
    switches = []
    profiles = []
    scores = {}
    for base in ("ridge", "ensemble"):
        p["dynamic_" + base], choices = selector(p, calendar, base)
        switches.append(choices)
        for score in {v[0] for v in policies(base).values()}:
            if score not in scores:
                scores[score] = daily_rank_ic(p, score, "excess60")
                profiles.append(exposures(p, score))
    folds.to_csv(out / "folds.csv", index=False)
    checks.to_csv(out / "neutral_checks.csv", index=False)
    pd.concat(switches).to_csv(out / "selection.csv", index=False)
    pd.concat(profiles).sort_values(["model", "date"]).to_csv(out / "exposures.csv", index=False)
    ic = pd.DataFrame(scores).sort_index(axis=1)
    ic.to_csv(out / "rank_ic.csv")
    bootstrap(ic.dropna(), 60).to_csv(out / "rank_tests.csv", index=False)
    return p


def model_market(market, guard, label):
    if label not in ("guard", "guard_fit", "combined"):
        return market
    result = market.copy()
    result["active"] = market.active & ~guard.paused
    return result


def simulated_shock(nav, active):
    """Counterfactual frozen current inventory for three consecutive -7% shocks."""
    shock = 1 - 0.93**3
    stressed = nav.iloc[:-1].to_numpy() * (1 - shock * active.exposure.to_numpy())
    dd = 1 - stressed / nav.cummax().iloc[:-1].to_numpy()
    return dict(shock_worst_dd=dd.max(), shock_worst_loss=shock * active.exposure.max())


def run(frame, bars, pred, raw, reference, out, run_grids=True):
    if (out / "summary.json").exists():
        raise ValueError("Use a new run folder")
    out.mkdir(parents=True, exist_ok=True)
    idx = align_index(raw, bars)
    p = prepare_scores(frame, bars, pred, idx, out)
    market, q = tape(bars, p.date.min())
    guard = safety(idx).loc[market.index]
    guard.assign(active=market.active).to_csv(out / "guard.csv")
    ref = pd.read_csv(reference / "nav.csv", index_col=0, parse_dates=True)
    if not np.array_equal(market.index, ref.index):
        raise ValueError("Calendar mismatch")
    curves = {}
    rows = []
    stress = []
    orders = []
    logs = []
    trades = []
    stocks = []
    daily = []
    errors = {}
    for k, base in [(1, "ridge"), (5, "ensemble")]:
        cached = {}
        for name, (signal, mode) in policies(base).items():
            if signal not in cached:
                cached[signal] = ranks_for(p, signal)
            sub = model_market(market, guard, name)
            key = f"{name}_k{k}"
            for bps in (0, 20):
                alloc = LotPlanner(mode) if mode else None
                stats, v, j, tx, attempts, book = replay(
                    k, Rule(extra_bps=bps), sub, q, cached[signal], allocator=alloc
                )
                if name == "commit":
                    col = ("cost" if bps else "commit") + f"_k{k}"
                    err = float(np.max(np.abs(v.to_numpy() - ref[col].to_numpy())))
                    if not np.isfinite(err) or err > 1e-8:
                        raise ValueError("P24 does not match")
                    errors[col] = err
                record = dict(strategy=key, signal=signal, bps=bps, **stats, **trading_stats(sub, j, tx))
                stress.append(record)
                if bps:
                    continue
                curves[key] = v
                d = attribution(j, tx, q, idx)
                daily.append(d.assign(strategy=key))
                linked = d[["selection", "allocation", "cost"]].sum().to_dict()
                rows.append(
                    dict(
                        **record,
                        **risk(d),
                        **simulated_shock(v, d),
                        **linked,
                        excess=sum(linked.values()),
                        exposure=d.exposure.mean(),
                        zero_orders=alloc.missed if alloc else None,
                        checks=alloc.decisions if alloc else None,
                        mean_candidate=np.mean(alloc.picked) if alloc and alloc.picked else None,
                    )
                )
                stocks.append(by_stock(tx, book).assign(strategy=key))
                orders.extend(dict(strategy=key, **t) for t in attempts)
                trades.extend(dict(strategy=key, **t) for t in tx)
                logs.extend(dict(strategy=key, **t) for t in j)
        print("Completed", base, flush=True)
    v = pd.DataFrame(curves)
    for n in ["vn30", "vnindex"]:
        v[n] = market[n] / market[n].iloc[0]
    v.to_csv(out / "nav.csv")
    daily_returns = v.pct_change().dropna()
    ((1 + daily_returns).groupby(daily_returns.index.year).prod() - 1).to_csv(out / "annual.csv")
    pd.concat(daily).to_csv(out / "linked.csv", index=False)
    pd.concat(stocks).to_csv(out / "attribution.csv", index=False)
    for name, data in [("results", rows), ("orders", orders), ("journal", logs), ("fills", trades), ("stress", stress)]:
        pd.DataFrame(data).to_csv(out / (name + ".csv"), index=False)
    comparisons = []
    for refname in ("vn30", "commit"):
        delta = {}
        for key in curves:
            target = "vn30" if refname == "vn30" else "commit_" + key.split("_")[-1]
            if key != target and not key.startswith("unit_"):
                delta[key] = daily_returns[key] - daily_returns[target]
        for block in (20, 60, 120):
            comparisons.append(bootstrap(pd.DataFrame(delta), block).assign(reference=refname))
    pd.concat(comparisons).to_csv(out / "paired.csv", index=False)
    trace_lots(p, market, q, out)
    if run_grids:
        starts(p, market, q, out)
        capital_checks(p, market, q, out)
    info = dict(
        start=str(v.index[0].date()),
        end=str(v.index[-1].date()),
        books=len(curves),
        sessions=len(v),
        stress_runs=len(stress),
        fills=len(trades),
        source="PROXY",
        errors=errors,
        blocked_active=int((guard.paused & market.active).sum()),
    )
    for stem in ("windows", "capital"):
        info[stem] = len(pd.read_csv(out / f"{stem}.csv"))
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
    run(frame, bars, pred, pd.read_parquet(args.data / "raw/VN30.parquet"), args.reference, args.output)


if __name__ == "__main__":
    main()
