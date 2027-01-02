"""Contrast below-lot exit handling with a fully reconciled baseline."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.research.lab import simulate
from src.research.lab_models import forecast
from src.research.robustness import fingerprint, market_inputs, panel, protocol, settings


def compare(bars, pred, out):
    reference = pd.read_csv(out / "nav.csv", index_col=0, parse_dates=True)
    market, quotes = market_inputs(bars, pred.date.min())
    rows = []
    curves = {}
    for k, model in [(1, "ridge"), (5, "ensemble")]:
        for relax in (False, True):
            key = ("one_lot" if relax else "baseline") + f"_k{k}"
            stats, eq, orders = simulate(pred, model, 60, settings(k), market, quotes, None, one_lot_exit=relax)
            nav = eq / eq.iloc[0]
            if not relax and (
                not nav.index.as_unit("ns").equals(reference.index.as_unit("ns"))
                or not np.allclose(nav, reference[key], rtol=1e-7)
            ):
                raise ValueError("Unmatched baseline")
            below = [
                x
                for x in orders
                if x["side"] == "sell" and quotes[pd.Timestamp(x["date"])][x["symbol"]].open_capacity < 100
            ]
            rows.append(dict(strategy=key, **stats, relaxed_fills=len(below)))
            curves[key] = nav
    pd.DataFrame(rows).to_csv(out / "exit_stress.csv", index=False)
    pd.DataFrame(curves).to_csv(out / "exit_nav.csv")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--data", type=Path, default=Path("data"))
    args = cli.parse_args()
    cfg = protocol()
    frame, bars = panel(args.data, cfg["train_cutoff"])
    if fingerprint(frame) != cfg["history_fingerprint"]:
        raise ValueError("Wrong development snapshot")
    pred, _ = forecast(frame, 60, 3, cfg["seeds"], 5)
    compare(bars, pred, args.output)
