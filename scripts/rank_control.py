"""Benchmark the ordering against random permutations under P24 constraints."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.research.execution import Rule, ranks_for, replay, tape
from src.research.lab_models import forecast
from src.research.robustness import fingerprint, panel, protocol


def scramble(ranks, scope, rng):
    if scope not in ("all", "top15"):
        raise ValueError("Unknown universe")
    result = {}
    for day, names in ranks.items():
        count = len(names) if scope == "all" else min(len(names), 15)
        new = names[:count]
        rng.shuffle(new)
        result[day] = new + names[count:]
    return result


def control(bars, pred, out, reps=200):
    market, quotes = tape(bars, pred.date.min())
    ref = pd.read_csv(out / "nav.csv", index_col=0)
    rows = []
    for k, model in [(1, "ridge"), (5, "ensemble")]:
        ranks = ranks_for(pred, model)
        original = replay(k, Rule(), market, quotes, ranks)[1]
        if not np.allclose(original, ref[f"commit_k{k}"]):
            raise ValueError("Different execution baseline")
        for scope in ["top15", "all"]:
            for rep in range(reps):
                rng = np.random.default_rng([20261230, k, rep])
                names = scramble(ranks, scope, rng)
                stats, nav, *_ = replay(k, Rule(), market, quotes, names)
                rows.append(
                    dict(k=k, scope=scope, rep=rep, **stats, since_2022=nav.iloc[-1] / nav.loc["2021"].iloc[-1] - 1)
                )
            print(k, scope, len(rows), flush=True)
    pd.DataFrame(rows).to_csv(out / "rank_control.csv", index=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    cfg = protocol()
    frame, bars = panel(args.data, cfg["train_cutoff"])
    if fingerprint(frame) != cfg["history_fingerprint"]:
        raise ValueError("Different snapshot")
    p, _ = forecast(frame, 60, 3, cfg["seeds"], 5)
    control(bars, p, args.output)
