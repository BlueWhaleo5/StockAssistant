"""P40: verify the last pre-existing flat close and freeze the next research cohort."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.paper.registry import checksum, definition, file_sig, publish
from src.research.benchmark_relative import model_market, policies
from src.research.controls import neutralize, safety, selector
from src.research.execution import Rule, ranks_for, replay, tape
from src.research.lab_models import forecast
from src.research.relative import align_index, relative_models
from src.research.robustness import panel, protocol
from src.research.small_capital import LotPlanner

PRIOR = "2026-12-29"
ORIGIN = "2026-12-30"
PRIOR_MANIFEST = "ae31b7677c2f1eeb277a180a0c2f128ece1f89b97c445257e6449da1813238b6"
COHORT = ("commit", "relative", "beat", "fit", "neutral", "dynamic", "guard", "combined")


def audit_flat(folder, index, feeds):
    """Only certifies the cash outcome if all prior holdings and orders are empty."""
    manifest = folder / "manifest.json"
    if file_sig(manifest) != PRIOR_MANIFEST:
        raise ValueError("Not the locked P28 origin")
    info = json.loads(manifest.read_text())
    for file, signature in info["files"].items():
        if file_sig(folder / file) != signature:
            raise ValueError("Altered P28 file")
    j = pd.read_csv(folder / "journal.csv")
    if (
        info["end"] != PRIOR
        or not j.date.eq(PRIOR).all()
        or j.strategy.nunique() != info["books"]
        or not j.nav.eq(j.cash).all()
        or j[["positions", "queued", "pending_sales"]].ne(0).any().any()
        or j[["buy_plan", "sell_plan"]].fillna("{}").ne("{}").any().any()
    ):
        raise ValueError("A stock tape is required")
    old = index[index.date <= PRIOR].sort_values("date").set_index("date")
    if len(old) < 200 or old.index[-1] != pd.Timestamp(PRIOR) or old.index.has_duplicates:
        raise ValueError("Missing prior VN30 history")
    if set(feeds) != {"KBS", "VCI"}:
        raise ValueError("Need both primary and comparison feeds")
    prices = []
    for name, feed in feeds.items():
        f = feed.set_index("date").sort_index()
        overlap = old.index[-5:]
        if (
            f.index.has_duplicates
            or pd.Timestamp(ORIGIN) not in f.index
            or not np.allclose(f.close.reindex(overlap), old.close.loc[overlap], atol=0.01, rtol=0)
        ):
            raise ValueError("Feed overlap mismatch")
        last = f.loc[ORIGIN]
        prices.append(dict(source=name, open=last.open, close=last.close, volume=last.volume))
    check = pd.DataFrame(prices)
    if (
        not np.isfinite(check[["open", "close"]]).all().all()
        or (check[["open", "close"]] <= 0).any().any()
        or (check[["open", "close"]].max() - check[["open", "close"]].min() > 0.01).any()
    ):
        raise ValueError("Provider price disagreement")
    close = float(check.iloc[0].close)
    ma = (old.close.tail(199).sum() + close) / 200
    if close > ma:
        raise ValueError("Full stock tape required to prepare next orders")
    return dict(
        start=PRIOR,
        end=ORIGIN,
        books=info["books"],
        sessions=1,
        fills=0,
        return_net=0.0,
        vn30=close / old.close.iloc[-1] - 1,
        close=close,
        ma200=ma,
        source_manifest=PRIOR_MANIFEST,
        evidence=prices,
        status="insufficient",
    )


def spec():
    cfg = definition(ORIGIN)
    cfg["policies"] = {
        k: {name: policies(base)[name] for name in COHORT} for k, base in [(1, "ridge"), (5, "ensemble")]
    }
    cfg["conditions"] = dict(min_sessions=60, min_closed=10, manual_review_only=True, reference="commit")
    return cfg


def decision_hash(bars, pred):
    keep = ["date", "symbol", "open", "close", "volume", "reference", "open_capacity", "vn30", "vnindex"]
    return checksum([bars[keep], pred.drop(columns="ret_fwd_60")], pd.Timestamp(PRIOR))


def freeze(folder, index, feeds, root, bars, pred):
    evidence = audit_flat(folder, index, feeds)
    config = spec()
    if bars.date.max() != pd.Timestamp(PRIOR) or pred.date.max() != pd.Timestamp(PRIOR):
        raise ValueError("Need aligned pre-lock decision inputs")
    seal = dict(definition=config, evidence=evidence, prelock=decision_hash(bars, pred))
    root.mkdir(parents=True, exist_ok=True)
    path = root / "seal.json"
    content = json.dumps(seal, sort_keys=True, indent=2)
    if path.exists() and path.read_text() != content:
        raise ValueError("Cannot silently replace the original seal")
    if not path.exists():
        with path.open("x") as f:
            f.write(content)
    print(evidence)
    return path


def verify_seal(root, expected):
    path = root / "seal.json"
    if file_sig(path) != expected:
        raise ValueError("Check original seal hash")
    saved = json.loads(path.read_text())
    if saved["definition"] != json.loads(json.dumps(spec())):
        raise ValueError("Changed implementation, environment or model policy")
    return saved


def advance(frame, bars, pred, index, root, expected):
    seal = verify_seal(root, expected)
    if decision_hash(bars, pred) != seal["prelock"]:
        raise ValueError("Pre-lock prices or forecasts changed")
    idx = align_index(index, bars)
    if (
        idx.index[-1] <= pd.Timestamp(ORIGIN)
        or pd.Timestamp(ORIGIN) not in idx.index
        or abs(idx.loc[ORIGIN, "close"] - seal["evidence"]["close"]) > 0.01
        or abs(idx.close.rolling(200).mean().loc[ORIGIN] - seal["evidence"]["ma200"]) > 0.01
    ):
        raise ValueError("Need new complete sessions after the lock")
    p, _ = relative_models(frame, pred, idx)
    p, _ = neutralize(p, frame, bars, idx)
    calendar = pd.DatetimeIndex(p.date.unique()).sort_values()
    market, q = tape(bars, pd.Timestamp(ORIGIN))
    if market.active.iloc[0] or not market.index.isin(calendar).all():
        raise ValueError("Revised origin or incomplete predictions")
    guard = safety(idx).loc[market.index]
    rows = []
    txs = []
    journal = []
    for k, base in ((1, "ridge"), (5, "ensemble")):
        p["dynamic_" + base], _ = selector(p, calendar, base)
        for label in COHORT:
            score, allocation = policies(base)[label]
            sub = model_market(market, guard, label)
            planner = LotPlanner(allocation) if allocation else None
            stats, nav, j, tx, _, book = replay(k, Rule(), sub, q, ranks_for(p, score), allocator=planner)
            if j[0]["queued"] or j[0]["positions"]:
                raise ValueError("Inconsistent origin")
            closed = sum(t["side"] == "buy" for t in tx) - len(book.positions)
            status = "review" if len(nav) > 60 and closed >= 10 else "insufficient"
            key = f"{label}_k{k}"
            rows.append(dict(strategy=key, closed=closed, status=status, **stats))
            txs.extend(dict(strategy=key, **t) for t in tx)
            journal.extend(dict(strategy=key, **a) for a in j)
    artifacts = dict(
        results=pd.DataFrame(rows).assign(
            vn30=market.vn30.iloc[-1] / market.vn30.iloc[0] - 1, active_return=lambda d: d.total_return - d.vn30
        ),
        journal=pd.DataFrame(journal),
        fills=pd.DataFrame(
            txs,
            columns=[
                "strategy",
                "symbol",
                "date",
                "side",
                "shares",
                "price",
                "value",
                "fees",
                "entry_date",
                "net_return",
            ],
        ),
    )
    # Digest only decision information, never forward returns that mature on later dates.
    decisions = p.drop(columns=["excess60", "ret_fwd_60"])
    output = dict(
        end=str(market.index[-1].date()),
        sessions=len(market) - 1,
        books=len(rows),
        fills=len(txs),
        vn30=market.vn30.iloc[-1] / market.vn30.iloc[0] - 1,
        seal=expected,
    )
    return publish(root / "runs", spec(), [bars, decisions], artifacts, output)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--seal", required=True)
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--as-of", required=True)
    args = cli.parse_args()
    verify_seal(args.root, args.seal)
    frame, bars = panel(args.data, args.as_of)
    if bars.date.max() != pd.Timestamp(args.as_of):
        raise ValueError("Missing as-of date")
    pred, _ = forecast(frame, 60, 3, protocol()["seeds"], 5)
    dest = advance(frame, bars, pred, pd.read_parquet(args.data / "raw/VN30.parquet"), args.root, args.seal)
    print(dest)


if __name__ == "__main__":
    main()
