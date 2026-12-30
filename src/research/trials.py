"""Run P23-P27 with common fills, controls and matched forecast cohorts."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.research.attribution import attribution, decay
from src.research.calibrate import METHODS, calibrate, evaluate, gates
from src.research.execution import Rule, ranks_for, replay, scenarios, tape
from src.research.lab_models import forecast
from src.research.robustness import bootstrap, fingerprint, panel, protocol


def policies():
    rules = scenarios()
    rules.update({m: Rule(gate=m) for m in ["matched", *METHODS]})
    rules.update({m: Rule(risk=m) for m in ["vol", "stop", "both"]})
    return rules


def lookup(d):
    return {name: v.groupby("date").symbol.agg(set).to_dict() for name, v in gates(d).items()}


def run(bars, pred, out, reference, auction=None):
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        raise ValueError("Use a new experiment directory")
    market, quotes = tape(bars, pred.date.min(), auction)
    if not np.array_equal(market.index.to_numpy(), np.sort(pred.date.unique())):
        raise ValueError("Market and forecast sessions differ")
    ref = pd.read_csv(reference / "nav.csv", index_col=0, parse_dates=True)
    if not np.array_equal(ref.index, market.index):
        raise ValueError("Different reference calendar")
    files = {"calibration": [], "bins": [], "calibration_tests": [], "folds": [], "attribution": []}
    scores = []
    logs = []
    fills = []
    audit = []
    curves = {}
    errors = {}
    for k, n in [(1, "ridge"), (5, "ensemble")]:
        d, f = calibrate(pred, n, market.index)
        allowed = lookup(d)
        for key, t in zip(["calibration", "bins", "calibration_tests", "folds"], [*evaluate(d), f]):
            files[key].append(t.assign(model=n))
        ranks = ranks_for(pred, n)
        rules = policies()
        if auction:
            for key in ("median", "thin", "stress"):
                del rules[key]
        first = d.date.min()
        # Start all calibrated books at the same close, flat. Include an ungated control.
        rules["same_start"] = Rule()
        exclusions = {}
        for name in [*rules, "omit1", "omit3"]:
            rule = rules.get(name, Rule())
            label = f"{name}_k{k}"
            sub = market.loc[first:] if rule.gate or name == "same_start" else market
            stat, nav, j, tx, attempts, book = replay(
                k, rule, sub, quotes, ranks, allowed.get(rule.gate), exclusions.get(name, ())
            )
            if name == "baseline":
                error = float(np.abs(nav.to_numpy() - ref[label].to_numpy()).max())
                if not np.isfinite(error) or error > 1e-7:
                    raise ValueError("Baseline mismatch")
                errors[label] = error
            attr = attribution(tx, book)
            if not attr.empty:
                files["attribution"].append(attr.assign(strategy=label))
            if name == "commit":
                top = attr.loc[attr.pnl > 0, "symbol"].tolist()
                exclusions = {"omit1": top[:1], "omit3": top[:3]}
            scores.append(
                dict(
                    strategy=label,
                    start=sub.index.min(),
                    sessions=len(sub),
                    **stat,
                    omitted=" ".join(exclusions.get(name, [])),
                )
            )
            logs.extend(dict(strategy=label, **row) for row in j)
            fills.extend(dict(strategy=label, **row) for row in tx)
            audit.extend(dict(strategy=label, **row) for row in attempts)
            curves[label] = nav
        print("replayed", n, flush=True)
    for name, blocks in files.items():
        pd.concat(blocks, ignore_index=True).to_csv(out / f"{name}.csv", index=False)
    for name, rows in [("results", scores), ("journal", logs), ("fills", fills), ("orders", audit)]:
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False)
    nav = pd.DataFrame(curves)
    for idx in ["vn30", "vnindex"]:
        nav[idx] = market[idx] / market[idx].iloc[0]
    nav.to_csv(out / "nav.csv")
    annual = []
    for key in nav:
        series = nav[key].dropna().pct_change().dropna()
        for year, g in series.groupby(series.index.year):
            annual.append(dict(strategy=key, year=year, days=len(g), total_return=(1 + g).prod() - 1))
    pd.DataFrame(annual).to_csv(out / "annual.csv", index=False)
    tests = []
    for b in (20, 60):
        for names, base in [
            (["baseline", "median", "thin", "cost", "stress", "vol", "stop", "both"], "commit"),
            (["same_start", *METHODS], "matched"),
        ]:
            delta = {}
            for k in (1, 5):
                for name in names:
                    key = f"{name}_k{k}"
                    if key not in nav:
                        continue
                    short = nav[[key, f"{base}_k{k}"]].dropna().pct_change().dropna()
                    delta[key] = short.iloc[:, 0] - short.iloc[:, 1]
            tests.append(bootstrap(pd.DataFrame(delta).dropna(), b).assign(reference=base))
    pd.concat(tests).to_csv(out / "paired.csv", index=False)
    decay(bars, pred, out)
    info = dict(
        start=str(nav.index[0].date()),
        end=str(nav.index[-1].date()),
        sessions=len(nav),
        strategies=len(scores),
        fills=len(fills),
        baseline_error=errors,
        source="CAPACITY_FILE" if auction else "PROXY",
        observations=len(pred),
        models=protocol()["models"],
    )
    (out / "summary.json").write_text(json.dumps(info, indent=2))
    print(info)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--reference", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--auction", type=Path)
    args = cli.parse_args()
    cfg = protocol()
    frame, bars = panel(args.data, cfg["train_cutoff"])
    if fingerprint(frame) != cfg["history_fingerprint"]:
        raise ValueError("Different development data")
    pred, _ = forecast(frame, 60, 3, cfg["seeds"], 5)
    run(bars, pred, args.output, args.reference, args.auction)


if __name__ == "__main__":
    main()
