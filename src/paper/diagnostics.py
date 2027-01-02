"""Measure sell queues from end-of-session checkpoints without modifying books."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd


def queues(folder: Path):
    path = folder / "paper.sqlite"
    columns = ["strategy", "symbol", "signal", "resolved", "pending_closes", "still_pending"]
    rows = []
    pending: dict[tuple[str, str], dict] = {}
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for day, states in db.execute("SELECT day,states FROM shadow_days ORDER BY day"):
            active = {(name, s) for name, book in json.loads(states).items() for s in book["to_sell"]}
            for key in pending.keys() - active:
                row = pending.pop(key)
                row.update(resolved=day, still_pending=False)
            for name, sym in sorted(active):
                if (name, sym) not in pending:
                    item = dict(
                        strategy=name, symbol=sym, signal=day, resolved=None, pending_closes=0, still_pending=True
                    )
                    pending[name, sym] = item
                    rows.append(item)
                pending[name, sym]["pending_closes"] += 1
    df = pd.DataFrame(rows, columns=columns).sort_values(["pending_closes", "signal"], ascending=[False, True])
    df.to_csv(folder / "sell_queues.csv", index=False)
    return df


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    queues(cli.parse_args().folder)
