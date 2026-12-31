"""Frozen personal validation. Uses the P40 engine without modifying src or its seal."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.paper.independent import ORIGIN, decision_hash, verify_seal
from src.paper.registry import file_sig, publish
from src.research.execution import KEY, Rule, ranks_for, replay, tape
from src.research.lab_models import forecast
from src.research.relative import align_index, relative_models
from src.research.restarts import windows
from src.research.robustness import fingerprint, panel, protocol
from src.research.small_capital import LotPlanner

SEAL = "29594327509922a534d437aca669cae336a665a42393ab9f9f57f36d9865e6b0"
CAPITALS = tuple(range(2_000_000, 10_000_001, 1_000_000))
METHODS = ("P24", "P35_beat", "P36_fit", "momentum20")
SEEDS = tuple(range(32))


def rankings(frame, p):
    scores = p[KEY + ["ridge", "beat"]].merge(frame[KEY + ["ret_20"]], on=KEY, how="left", validate="1:1")
    if not np.isfinite(scores[["ridge", "beat", "ret_20"]]).all().all():
        raise ValueError("Incomplete score panel")
    ridge = ranks_for(scores, "ridge")
    yield "P24", ridge
    yield "P35_beat", ranks_for(scores, "beat")
    yield "P36_fit", ridge
    yield "momentum20", ranks_for(scores, "ret_20")
    universe = {d: sorted(pool) for d, pool in ridge.items()}
    for seed in SEEDS:
        orders = {}
        for day, pool in universe.items():
            rng = np.random.default_rng([20261231, seed, day.toordinal()])
            orders[day] = [pool[i] for i in rng.permutation(len(pool))]
        yield f"random_{seed:02}", orders


def evaluate(name, ranks, capital, market, quotes, bps=0):
    allocator = LotPlanner("fit") if name == "P36_fit" else None
    stats, nav, journal, tx, attempts, book = replay(
        1, Rule(extra_bps=bps), market, quotes, ranks, initial=capital, allocator=allocator
    )
    if any(j["positions"] > 1 or j["cash"] < -0.01 for j in journal) or any(t["shares"] % 100 for t in tx):
        raise ValueError("Single-position, cash or board lot violation")
    closed = sum(t["side"] == "buy" for t in tx) - len(book.positions)
    ref = market.vn30.iloc[-1] / market.vn30.iloc[0] - 1
    row = dict(
        method=name,
        capital=capital,
        start=str(market.index[0].date()),
        end=str(market.index[-1].date()),
        sessions=len(market) - 1,
        extra_bps=bps,
        vn30=ref,
        closed=closed,
        final_nav=journal[-1]["nav"],
        excess=stats["total_return"] - ref,
        **stats,
    )
    return row, nav, journal, tx, attempts


def history(frame, bars, p, out):
    if fingerprint(frame) != protocol()["history_fingerprint"]:
        raise ValueError("Unexpected historical panel")
    out.mkdir(parents=True, exist_ok=True)
    market, q = tape(bars, p.date.min())
    summary, starts, trades, curves = [], [], [], {}
    periods = [market.loc[ix] for ix in windows(market.index)]
    for name, ranks in rankings(frame, p):
        for cash in CAPITALS:
            row, nav, _, fills, _ = evaluate(name, ranks, cash, market, q)
            summary.append(row)
            if name in METHODS:
                curves[f"{name}_{cash}"] = nav
                trades.extend(dict(method=name, capital=cash, **t) for t in fills)
                summary.append(evaluate(name, ranks, cash, market, q, 20)[0])
            for span in periods:
                starts.append(evaluate(name, ranks, cash, span, q)[0])
        print(name, len(starts), flush=True)
    pd.DataFrame(summary).to_csv(out / "runs.csv", index=False)
    pd.DataFrame(starts).to_csv(out / "restarts.csv", index=False)
    pd.DataFrame(trades).to_csv(out / "fills.csv", index=False)
    pd.DataFrame(curves).to_csv(out / "nav.csv")


def definition():
    from hashlib import sha256

    return dict(
        engine=SEAL,
        origin=ORIGIN,
        capitals=list(CAPITALS),
        slots=1,
        methods=list(METHODS),
        random_seeds=list(SEEDS),
        primary="P24",
        comparisons=["vn30", "momentum20", "random_median"],
        min_sessions=60,
        min_closed=10,
        annual_screen=dict(min_sessions=250, cagr_gap=0.05, sharpe=1.0, max_drawdown=0.20),
        automatic_promotion=False,
        trading=False,
        script=sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
    )


def initial(seal):
    info = seal["evidence"]
    if info["end"] != ORIGIN or not 0 < info["close"] <= info["ma200"]:
        raise ValueError("Cannot certify an inactive origin")
    names = list(METHODS) + [f"random_{seed:02}" for seed in SEEDS]
    return pd.DataFrame(
        [
            dict(
                date=ORIGIN,
                method=name,
                capital=cash,
                cash=cash,
                nav=cash,
                positions=0,
                queued=0,
                pending_sales=0,
                sessions=0,
                closed=0,
                status="insufficient",
                vn30=info["close"],
                ma200=info["ma200"],
            )
            for name in names
            for cash in CAPITALS
        ]
    )


def lock(root, seal):
    root.mkdir(exist_ok=True, parents=True)
    dest = root / "lock.json"
    if dest.exists() or (root / "initial.csv").exists():
        raise FileExistsError("Use existing lock")
    initial(seal).to_csv(root / "initial.csv", index=False, lineterminator="\n")
    spec = dict(definition=definition(), initial=file_sig(root / "initial.csv"))
    with dest.open("xb") as f:
        f.write(json.dumps(spec, sort_keys=True, indent=2).encode())
    return file_sig(dest)


def check(root, expected):
    path = root / "lock.json"
    if file_sig(path) != expected:
        raise ValueError("Invalid lock digest")
    info = json.loads(path.read_bytes())
    if info["definition"] != definition() or info["initial"] != file_sig(root / "initial.csv"):
        raise ValueError("Revised script, protocol or starting capital")
    return info


def eligible_date(day, now):
    if day <= ORIGIN or day > str(now.date()) or (day == str(now.date()) and now.hour < 17):
        raise ValueError("Require a complete session after origin, local cutoff 17:00")


def advance(root, info, frame, bars, p, idx):
    market, quotes = tape(bars, pd.Timestamp(ORIGIN))
    if market.index[0] != pd.Timestamp(ORIGIN) or market.active.iloc[0] or len(market) < 2:
        raise ValueError("Invalid or active origin")
    if not idx.loc[ORIGIN:].index.equals(market.index):
        raise ValueError("Mismatched benchmark sessions")
    dates = pd.DatetimeIndex(p.loc[p.date >= ORIGIN, "date"].unique()).sort_values()
    if not dates.equals(market.index):
        raise ValueError("Incomplete forecast sessions")
    counts = p.groupby("date").size()
    required = counts.shift().rolling(20, min_periods=10).median() * 0.9
    if (counts < required).loc[ORIGIN:].any():
        raise ValueError("Insufficient coverage vs trailing panel. Verify data manually")
    summary, journal, fills, orders = [], [], [], []
    for name, ranks in rankings(frame[frame.date >= ORIGIN], p[p.date >= ORIGIN]):
        for cash in CAPITALS:
            row, _, log, tx, attempts = evaluate(name, ranks, cash, market, quotes)
            if log[0]["queued"] or log[0]["positions"]:
                raise ValueError("Nonempty starting book")
            mature = (
                row["sessions"] >= info["definition"]["min_sessions"]
                and row["closed"] >= info["definition"]["min_closed"]
            )
            if any(j["stale"] for j in log):
                raise ValueError("Missing held security mark")
            screen = info["definition"]["annual_screen"]
            annual_status = "insufficient"
            if mature and row["sessions"] >= screen["min_sessions"]:
                ref = (1 + row["vn30"]) ** (365.25 / (market.index[-1] - market.index[0]).days) - 1
                meets = (
                    row["cagr"] - ref >= screen["cagr_gap"]
                    and row["sharpe"] >= screen["sharpe"]
                    and row["max_drawdown"] <= screen["max_drawdown"]
                )
                annual_status = "meets_numeric_thresholds" if meets else "below_thresholds"
            summary.append(dict(status="review" if mature else "insufficient", annual_screen=annual_status, **row))
            for dest, events in [(journal, log), (fills, tx), (orders, attempts)]:
                dest.extend(dict(method=name, capital=cash, **t) for t in events)
    results = pd.DataFrame(summary)
    index = ["method", "capital"]
    core = results.loc[results.method.isin(METHODS)].copy()
    random = results[~results.method.isin(METHODS)].groupby("capital").total_return.median()
    momentum = core[core.method == "momentum20"].set_index("capital").total_return
    core["vs_random_median"] = core.total_return - core.capital.map(random)
    core["vs_momentum"] = core.total_return - core.capital.map(momentum)
    artifacts = dict(
        overview=core,
        results=results,
        journal=pd.DataFrame(journal),
        fills=pd.DataFrame(
            fills,
            columns=index + ["date", "symbol", "side", "shares", "price", "value", "fees", "entry_date", "net_return"],
        ),
        orders=pd.DataFrame(
            orders, columns=index + ["signal", "date", "symbol", "side", "requested", "filled", "reason"]
        ),
    )
    decisions = p[KEY + ["beat", "ridge"]].merge(frame[KEY + ["ret_20"]], on=KEY, validate="1:1")
    inputs = [bars[KEY + ["open", "close", "volume", "reference", "open_capacity", "vn30", "vnindex"]], decisions]
    meta = dict(end=str(market.index[-1].date()), sessions=len(market) - 1, books=len(results), fills=len(fills))
    return publish(root / "forward", info, inputs, artifacts, meta)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init", "history", "update"])
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--root", type=Path, default=Path("reports/personal"))
    parser.add_argument("--p40", type=Path, default=Path("reports/independent"))
    parser.add_argument("--lock")
    parser.add_argument("--as-of")
    args = parser.parse_args()
    seal = verify_seal(args.p40, SEAL)
    if args.action == "init":
        print(lock(args.root, seal))
        return
    cfg = protocol()
    end = cfg["train_cutoff"]
    if args.action == "update":
        info = check(args.root, args.lock)
        end = pd.Timestamp(args.as_of).date().isoformat() if args.as_of else ""
        eligible_date(end, pd.Timestamp.now(tz="Asia/Ho_Chi_Minh"))
    elif (args.root / "history").exists():
        raise FileExistsError("Use a fresh history root")
    frame, bars = panel(args.data, end)
    raw = pd.read_parquet(args.data / "raw/VN30.parquet")
    idx = align_index(raw, bars)
    if idx.index[-1] != pd.Timestamp(end) or not raw.loc[raw.date <= end, "date"].isin(idx.index).all():
        raise ValueError("Missing market session")
    pred, _ = forecast(frame, 60, 3, cfg["seeds"], 5)
    if args.action == "update":
        if decision_hash(bars, pred) != seal["prelock"]:
            raise ValueError("Revised P40 inputs")
        if (
            abs(idx.loc[ORIGIN, "close"] - seal["evidence"]["close"]) > 0.01
            or abs(idx.close.rolling(200).mean().loc[ORIGIN] - seal["evidence"]["ma200"]) > 0.01
        ):
            raise ValueError("Revised initial benchmark")
    p, _ = relative_models(frame, pred, idx)
    if args.action == "history":
        history(frame, bars, p, args.root / "history")
    else:
        print(advance(args.root, info, frame, bars, p, idx))


if __name__ == "__main__":
    main()
