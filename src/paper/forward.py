"""Advance the H60 research books after the development cutoff, offline only."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from src.research.reliability import (
    KEY,
    H,
    experiment_id,
    forecast,
    panel,
    protocol,
    replay,
    research_inputs,
    screen,
    summarize,
)


def lineage(frame, bars, p, gates, until):
    """Hash inputs to decisions. Future labels themselves mature as data arrives."""
    sha = hashlib.sha256()
    for data in (frame[KEY + ["ret_1"]], bars, p.drop(columns="ret_fwd_60")):
        chunk = data.loc[data.date <= until].sort_values(KEY)
        sha.update(pd.util.hash_pandas_object(chunk, index=False).values.tobytes())
    for key, group in sorted(gates.items()):
        sha.update(str(key).encode())
        for day, symbols in sorted(group.items()):
            if day <= until:
                sha.update(json.dumps([str(day), sorted(symbols)]).encode())
    return sha.hexdigest()


def advance(frame, bars, pred, selected, out):
    out.mkdir(parents=True, exist_ok=True)
    start = protocol()["train_cutoff"]
    stop = bars.date.max()
    if stop <= pd.Timestamp(start) or not bars.date.eq(start).any():
        raise ValueError("Expected cutoff and subsequent sessions")
    with TemporaryDirectory(dir=out) as tmp:
        market, p, gates = research_inputs(frame, bars, pred, selected, Path(tmp))
        identity = experiment_id(frame.iloc[:0], bars.iloc[:0], p.iloc[:0]) + ":" + start
        record = out / "lineage.json"
        if record.exists():
            old = json.loads(record.read_text())
            end = pd.Timestamp(old["end"])
            if old["experiment"] != identity or stop < end or lineage(frame, bars, p, gates, end) != old["digest"]:
                raise ValueError("Changed or shorter history. Use a new output directory.")
        elif (out / "paper.sqlite").exists():
            raise ValueError("Missing shadow lineage")
        # Write-ahead guard also covers a restart after a partial replay.
        meta = dict(experiment=identity, start=start, end=str(stop.date()), digest=lineage(frame, bars, p, gates, stop))
        temp = Path(tmp) / "lineage.json"
        temp.write_text(json.dumps(meta, indent=2))
        temp.replace(record)
        journal, trades = replay(frame, bars, market, p[p.date >= start], gates, out, identity)
        nav = summarize(journal, trades, market, out)
        for name in ("drift", "dynamic_weights", "adaptive_weights"):
            df = pd.read_csv(Path(tmp) / f"{name}.csv")
            df[df.date > start].to_csv(out / f"{name}.csv", index=False)
        meta.update(
            sessions=len(nav) - 1,
            books=journal.strategy.nunique(),
            fills=len(trades),
            active_sessions=int((market.vn30 > market.vn30.rolling(200).mean()).loc[lambda x: x.index > start].sum()),
        )
        (out / "summary.json").write_text(json.dumps(meta, indent=2))
        print(meta)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--as-of", required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    frame, bars = panel(args.data, args.as_of)
    if bars.date.max() != pd.Timestamp(args.as_of):
        raise ValueError("No session for requested date")
    pred, _ = forecast(frame, H, 3, protocol()["seeds"], 5)
    sel, _ = screen(frame)
    advance(frame, bars, pred, sel, args.output)


if __name__ == "__main__":
    main()
