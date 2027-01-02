"""P28. Immutable paper snapshots, versioned by code and model definition."""

import argparse
import hashlib
import json
import platform
import tempfile
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

import pandas as pd

from src.config import ROOT
from src.research.calibrate import METHODS, calibrate
from src.research.execution import KEY, ranks_for, replay, tape
from src.research.lab_models import forecast
from src.research.robustness import panel, protocol
from src.research.trials import lookup, policies

LOCK_DATE = "2026-12-29"


def definition(origin):
    modules = sorted((ROOT / "src").rglob("*.py"))
    digest = hashlib.sha256()
    for path in modules:
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return dict(
        source_hash=digest.hexdigest(),
        python=platform.python_version(),
        versions={n: version(n) for n in ["pandas", "numpy", "scikit-learn", "scipy", "lightgbm"]},
        config=protocol(),
        policies={n: asdict(p) for n, p in policies().items()},
        origin=origin,
        mode="history" if origin < LOCK_DATE else "prospective",
        execution="PROXY",
    )


def checksum(frames, stop):
    sig = hashlib.sha256()
    for f in frames:
        d = f.loc[f.date <= stop].sort_values(KEY)
        sig.update(json.dumps(d.columns.tolist()).encode())
        sig.update(pd.util.hash_pandas_object(d, index=False).values.tobytes())
    return sig.hexdigest()


def file_sig(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def publish(root, spec, frames, artifacts, info):
    """Replay deterministically from origin and reject revisions or partial replacements."""
    ident = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    folder = root / ident
    folder.mkdir(exist_ok=True, parents=True)
    previous = sorted(folder.glob("????-??-??/manifest.json"))
    until = info["end"]
    dest = folder / until
    prior = None
    if previous:
        last = previous[-1]
        old = json.loads(last.read_text())
        prior = file_sig(last)
        if old["version"] != ident or old["end"] > until:
            raise ValueError("Version mismatch or nonmonotonic snapshot")
        if old["inputs"] != checksum(frames, pd.Timestamp(old["end"])):
            raise ValueError("Revised decision history. Preserve the old run and use a separate registry.")
        for file, expected in old["files"].items():
            if file_sig(last.parent / file) != expected:
                raise ValueError("Corrupted prior artifact")
        if old["end"] == until:
            return dest
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        work = Path(tmp) / "new"
        work.mkdir()
        for name, df in artifacts.items():
            df.to_csv(work / (name + ".csv"), index=False)
        files = {f.name: file_sig(f) for f in work.iterdir()}
        manifest = dict(
            **info,
            version=ident,
            definition=spec,
            previous_manifest=prior,
            inputs=checksum(frames, pd.Timestamp(until)),
            files=files,
        )
        (work / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
        work.rename(dest)
    return dest


def record(bars, pred, root, origin=LOCK_DATE):
    if origin < protocol()["train_cutoff"] or not bars.date.eq(origin).any():
        raise ValueError("Invalid origin")
    market, quotes = tape(bars, pd.Timestamp(origin))
    calendar = pd.DatetimeIndex(pred.date.unique()).sort_values()
    stop = market.index[-1]
    if calendar[-1] != stop:
        raise ValueError("Incomplete forecast tail")
    decisions = [bars, pred.drop(columns="ret_fwd_60")]
    logs = []
    fills = []
    signals = []
    results = []
    for k, n in [(1, "ridge"), (5, "ensemble")]:
        ranks = ranks_for(pred, n)
        scores, _ = calibrate(pred, n, calendar)
        allowed = lookup(scores)
        visible = scores[KEY + METHODS].copy()
        decisions.append(visible)
        signals.append(visible[visible.date >= origin].assign(model=n))
        for name, rule in policies().items():
            label = f"{name}_k{k}"
            stats, eq, jour, tx, _, _ = replay(k, rule, market, quotes, ranks, allowed.get(rule.gate))
            logs.extend(dict(strategy=label, **r) for r in jour)
            fills.extend(dict(strategy=label, **r) for r in tx)
            # Keep actual count distinct from number of partial sell fills.
            closed = len(
                {
                    (r["symbol"], r["entry_date"])
                    for r in tx
                    if r["side"] == "sell"
                    and sum(
                        x["shares"] * (1 if x["side"] == "buy" else -1)
                        for x in tx
                        if x["symbol"] == r["symbol"] and x["entry_date"] == r["entry_date"]
                    )
                    == 0
                }
            )
            verdict = (
                "history" if origin < LOCK_DATE else ("review" if len(eq) > 60 and closed >= 10 else "insufficient")
            )
            results.append(dict(strategy=label, **stats, closed=closed, status=verdict))
    artifacts = dict(
        results=pd.DataFrame(results),
        journal=pd.DataFrame(logs),
        fills=pd.DataFrame(
            fills,
            columns=[
                "strategy",
                "date",
                "symbol",
                "side",
                "shares",
                "price",
                "value",
                "fees",
                "entry_date",
                "net_return",
            ],
        ),
        signals=pd.concat(signals, ignore_index=True),
    )
    info = dict(
        end=str(stop.date()),
        sessions=len(market) - 1,
        books=len(results),
        fills=len(fills),
        eligible_days=int(market.active.iloc[1:].sum()),
    )
    dest = publish(root, definition(origin), decisions, artifacts, info)
    print(dest, info)
    return dest


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--as-of", required=True)
    cli.add_argument("--origin", default=LOCK_DATE)
    cli.add_argument("--registry", type=Path, default=Path("reports/registry"))
    args = cli.parse_args()
    frame, bars = panel(args.data, args.as_of)
    if bars.date.max() != pd.Timestamp(args.as_of):
        raise ValueError("No data on requested session")
    p, _ = forecast(frame, 60, 3, protocol()["seeds"], 5)
    record(bars, p, args.registry, args.origin)


if __name__ == "__main__":
    main()
