"""Reliability benchmarks and isolated parallel paper books for HOSE."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.backtest.run import metrics
from src.paper.shadow import ShadowPool
from src.research.adaptive import GROUPS, TARGET, blend, drift, dynamic_weights, screen
from src.research.analysis import daily_rank_ic
from src.research.confidence import MODELS, H, calibration, confidence
from src.research.lab_data import KEY
from src.research.lab_models import forecast
from src.research.robustness import bootstrap, fingerprint, panel, protocol


def research_inputs(frame, bars, pred, selected, out):
    market = bars.drop_duplicates("date").set_index("date")[["vn30", "vnindex"]].sort_index()
    p = pred.merge(selected, on=KEY, validate="1:1", how="left")
    if len(p) != len(selected) or not np.allclose(p.ridge, p.full, atol=1e-8):
        raise ValueError("Ridge reference mismatch")
    scores = {name: daily_rank_ic(p, name, TARGET) for name in ["full", *GROUPS, "selected"]}
    pd.DataFrame(scores).to_csv(out / "feature_ic.csv")
    for key, names in [("dynamic", MODELS), ("adaptive", ["selected", *MODELS[1:]])]:
        w = dynamic_weights(p, market, names)
        w.loc[p.date.min() :].to_csv(out / f"{key}_weights.csv")
        p[key] = blend(p, w, names)
    calibration_rows = []
    gates = {}
    for name in ["ridge", "ensemble", "adaptive"]:
        table = confidence(p, name, market.index)
        calibration_rows.append(calibration(table).assign(model=name))
        table["ready"] = table.prob.notna()
        table["matched"] = table.ready & table.agree
        for rule in ("ready", "agree", "accept", "matched"):
            gates[name, rule] = table[table[rule]].groupby("date").symbol.agg(set).to_dict()
    pd.concat(calibration_rows).to_csv(out / "calibration.csv", index=False)
    pd.concat([drift(p, n, market.index) for n in ["ridge", "ensemble", "dynamic", "adaptive"]]).to_csv(
        out / "drift.csv", index=False
    )
    return market, p, gates


def replay(frame, bars, market, p, gates, out, experiment, through=None):
    if not (bars.split.eq(1).all() and bars.dividend.eq(0).all()):
        raise ValueError("This runner requires adjusted history")
    history = frame.pivot(index="date", columns="symbol", values="ret_1").reindex(market.index)
    overlay = market.vn30 > market.vn30.rolling(200).mean()
    bars = bars.sort_values(KEY).copy()
    bars["lag_vol"] = (
        bars.groupby("symbol").close.transform(lambda s: s.pct_change().shift().rolling(20).std()).fillna(0.02)
    )
    calendar = market.loc[p.date.min() : through].index
    if calendar.empty or not calendar.isin(p.date.unique()).all():
        raise ValueError("Missing forecast session")
    pool = ShadowPool(out / "paper.sqlite", experiment)
    try:
        previous = None
        if pool.last:
            previous = pool.last
            first = calendar.get_loc(pd.Timestamp(previous)) + 1
            calendar = calendar[first:]
        if len(calendar):
            ranks = {}
            for name in {policy.score for _, policy in pool.rules.values()}:
                ordered = p[p.date >= calendar[0]].sort_values(["date", name, "symbol"], ascending=[True, False, True])
                ranks[name] = ordered.groupby("date").symbol.agg(list).to_dict()
            grouped = bars.groupby("date")
            for date in calendar:
                day = str(date.date())
                quotes = {q.symbol: q for q in grouped.get_group(date).itertuples()}
                today = {n: r[date] for n, r in ranks.items()}
                valid = {key: lookup.get(date, set()) for key, lookup in gates.items()}
                pool.advance(day, previous, quotes, today, valid, bool(overlay.at[date]), history.loc[:date].tail(60))
                previous = day
        return pool.export()
    finally:
        pool.close()


def summarize(journal, trades, market, out):
    curves = {}
    rows = []
    for strategy, g in journal.groupby("strategy"):
        equity = pd.Series(g.nav.to_numpy(), index=pd.to_datetime(g.date.to_numpy()))
        tx = trades[trades.strategy == strategy]
        stats = metrics(equity, tx[tx.side == "sell"])
        curves[strategy] = equity / equity.iloc[0]
        rows.append(
            dict(
                strategy=strategy,
                **stats,
                active=(g.positions > 0).mean(),
                candidates=g.proposed.sum(),
                refused=g.refused.sum(),
                stale=g.stale.sum(),
                zero_capacity=g.zero_capacity.sum(),
                blocked_sells=g.blocked_sells.iloc[-1],
                cost_vnd=tx.fees.sum(),
            )
        )
    nav = pd.DataFrame(curves)
    for index in market:
        ref = market[index].reindex(nav.index)
        nav[index] = ref / ref.iloc[0]
    daily = nav.pct_change().iloc[1:]
    delta = {s: daily[s] - daily["baseline_" + s.split("_")[-1]] for s in curves if not s.startswith("baseline_")}
    for k in (1, 5):
        for a, b in [
            ("confidence", "matched"),
            ("combined", "without_gate"),
            ("dynamic", "alternate" if k == 1 else "baseline"),
            ("selected", "baseline" if k == 1 else "alternate"),
        ]:
            delta[f"{a}_vs_{b}_k{k}"] = daily[f"{a}_k{k}"] - daily[f"{b}_k{k}"]
    if len(daily) >= 60:
        pd.concat([bootstrap(pd.DataFrame(delta), b) for b in (20, 60)]).to_csv(out / "paired.csv", index=False)
    pd.DataFrame(rows).to_csv(out / "results.csv", index=False)
    nav.to_csv(out / "nav.csv")
    ((1 + daily).groupby(daily.index.year).prod() - 1).to_csv(out / "annual.csv")
    journal.to_csv(out / "journal.csv", index=False)
    trades.to_csv(out / "fills.csv", index=False)
    return nav


def experiment_id(frame, bars, pred):
    sha = hashlib.sha256()
    for obj in (frame[KEY + ["ret_1"]], bars, pred):
        sha.update(pd.util.hash_pandas_object(obj, index=False).values.tobytes())
    for f in ("reliability.py", "adaptive.py", "confidence.py", "../paper/shadow.py", "../paper/engine.py"):
        sha.update((Path(__file__).parent / f).read_bytes().replace(b"\r\n", b"\n"))
    sha.update(json.dumps(protocol(), sort_keys=True).encode())
    return sha.hexdigest()


def run(frame, bars, pred, selected, folds, out, reference=None, through=None):
    out.mkdir(exist_ok=True, parents=True)
    market, p, gates = research_inputs(frame, bars, pred, selected, out)
    key = experiment_id(frame, bars, p)
    journal, trades = replay(frame, bars, market, p, gates, out, key, through)
    nav = summarize(journal, trades, market, out)
    checks = {}
    if reference is not None:
        ref = pd.read_csv(reference / "nav.csv", index_col=0, parse_dates=True)
        for k, name in protocol()["models"].items():
            a = nav[f"baseline_k{k}"]
            b = ref[f"{name}_h60_k{k}"].reindex(nav.index)
            if not np.allclose(a, b, atol=1e-9, rtol=1e-7):
                raise ValueError(f"Baseline changed: {name}")
            checks[name] = float((a - b).abs().max())
    folds.to_csv(out / "selection.csv", index=False)
    meta = dict(
        experiment=key,
        source="PROXY",
        start=str(nav.index.min().date()),
        end=str(nav.index.max().date()),
        sessions=len(nav),
        books=journal.strategy.nunique(),
        trades=len(trades),
        max_error=checks,
    )
    (out / "summary.json").write_text(json.dumps(meta, indent=2))
    print(meta)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--validation", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--through", help="Replay through this session only. Reuse the same output to advance.")
    args = cli.parse_args()
    cfg = protocol()
    frame, bars = panel(args.data, cfg["train_cutoff"])
    if fingerprint(frame) != cfg["history_fingerprint"]:
        raise ValueError("Wrong development snapshot")
    pred, _ = forecast(frame, H, 3, cfg["seeds"], 5)
    selected, folds = screen(frame)
    run(frame, bars, pred, selected, folds, args.output, args.validation, args.through)


if __name__ == "__main__":
    main()
