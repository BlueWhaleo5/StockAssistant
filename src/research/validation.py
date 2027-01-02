"""Rebuild, fit and replay the HOSE historical proxy without changing live state."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import get_path, get_settings
from src.features.build import FEATURES
from src.research.analysis import daily_rank_ic, hac_mean
from src.research.factors import FACTOR_NAMES
from src.research.history import enrich, history
from src.research.lab import simulate
from src.research.lab_data import KEY, prepare
from src.research.lab_models import forecast
from src.research.model import rank_label, walk_forward_rank
from src.research.portfolio import deflated_sharpe

HORIZONS = (5, 10, 20, 60)
SEEDS = [1, 2]


def baseline(frame):
    d = frame.sort_values(KEY).reset_index(drop=True)
    d["label"] = rank_label(d, "ret_fwd_10")
    d["legacy"], _ = walk_forward_rank(d, FEATURES + FACTOR_NAMES, "label", get_settings()["validation"], 11, SEEDS)
    return d[[*KEY, "legacy"]].dropna()


def regimes(index):
    """Classify each return using the previous close."""
    ma = index.rolling(200).mean()
    return (index > ma).where(ma.notna()).shift().map({True: "above", False: "below"})


def replay(frame, bars, forecasts, legacy, folder, cutoff):
    folder.mkdir(parents=True, exist_ok=False)
    bars = bars.sort_values(KEY).reset_index(drop=True)
    market = bars.drop_duplicates("date").set_index("date")[["vn30", "vnindex"]]
    hist = frame.pivot(index="date", columns="symbol", values="ret_1").reindex(market.index)
    quotes = {d: {r.symbol: r for r in day.itertuples()} for d, day in bars.groupby("date")}
    costs = get_settings()["costs"]
    rows, curves, fills, splits = [], {}, [], {}
    stress = []
    for h, (pred, folds) in forecasts.items():
        splits[h] = folds
        if pred.duplicated(KEY).any() or not pred.date.isin(market.index).all():
            raise ValueError("Sai khóa dự báo")
        for fold in folds:
            start, end = pd.Timestamp(fold["test_start"]), pd.Timestamp(fold["train_end"])
            if market.index.get_loc(start) - market.index.get_loc(end) <= h + 1:
                raise ValueError("Nhãn huấn luyện chồng lên kỳ kiểm tra")
        if h == 10:
            pred = pred.merge(legacy, on=KEY, how="left", validate="1:1")
            if pred.legacy.isna().any():
                raise ValueError("Thiếu điểm đối chứng R2")
        pred = pred.assign(random=np.random.default_rng(2026).random(len(pred)))
        for name in pred.columns[3:]:
            ic = daily_rank_ic(pred, name, f"ret_fwd_{h}")
            for k, opt in [(1, False), (5, False)] + ([(5, True)] if name == "ensemble" else []):
                settings = dict(k=k, capital=k * 2_000_000, costs=costs, rebalance=10)
                stats, equity, trades = simulate(pred, name, h, settings, market, quotes, hist, opt)
                label = f"{name}_h{h}_k{k}" + ("_opt" if opt else "")
                curves[label] = equity / settings["capital"]
                if h == 10 and name in {"lightgbm", "legacy", "ensemble"}:
                    adverse = dict(costs, open_slippage=2 * costs["open_slippage"])
                    alt, _, _ = simulate(pred, name, h, dict(settings, costs=adverse), market, quotes, hist, opt)
                    stress.append(dict(strategy=label, slippage=adverse["open_slippage"], **alt))
                fills.extend(dict(strategy=label, **trade) for trade in trades)
                rows.append(
                    dict(strategy=label, k=k, horizon=h, rank_ic=ic.mean(), ic_t=hac_mean(ic, h - 1)["hac_t"], **stats)
                )
    nav = pd.DataFrame(curves)
    if nav.isna().any().any() or nav.index.max() > pd.Timestamp(cutoff):
        raise ValueError("Sai khoảng kiểm định")
    daily = nav.pct_change().iloc[1:]
    srs = (daily.mean() / daily.std().replace(0, np.nan)).fillna(0).tolist()
    for index in market:
        ref = market[index].reindex(nav.index)
        nav[index] = ref / ref.iloc[0]
    states = regimes(market.vn30).reindex(daily.index)
    for row in rows:
        r = daily[row["strategy"]]
        delta = r - nav.vn30.pct_change().iloc[1:]
        row.update(dsr_run=deflated_sharpe(r, srs), excess_t=hac_mean(delta, 59)["hac_t"])
        for state in ("above", "below"):
            row[state] = (1 + r[states == state]).prod() - 1
    nav.to_csv(folder / "nav.csv")
    ((1 + nav.pct_change().fillna(0)).groupby(nav.index.year).prod() - 1).to_csv(folder / "annual.csv")
    pd.DataFrame(rows).to_csv(folder / "metrics.csv", index=False)
    pd.DataFrame(fills).to_csv(folder / "fills.csv", index=False)
    pd.DataFrame(stress).to_csv(folder / "stress.csv", index=False)
    meta = dict(
        source="PROXY",
        cutoff=cutoff,
        seeds=SEEDS,
        costs=costs,
        rebalance=10,
        folds=splits,
        start=str(nav.index.min().date()),
        end=str(nav.index.max().date()),
        rows=len(frame),
        symbols=frame.symbol.nunique(),
        fingerprint=hashlib.sha256(pd.util.hash_pandas_object(frame, index=False).values.tobytes()).hexdigest(),
    )
    (folder / "validation.json").write_text(json.dumps(meta, indent=2), encoding="utf8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--extra", type=Path)
    parser.add_argument("--cutoff", default="2026-10-30")
    args = parser.parse_args()
    raw = history(args.data, args.cutoff)
    f, bars, _ = prepare(raw, list(HORIZONS), 1e9, proxy=True)
    del raw
    frame = enrich(f, bars, args.extra or args.data)
    results = {h: forecast(frame, h, 3, SEEDS, 5) for h in HORIZONS}
    folder = get_path("reports") / "validation" / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    replay(frame, bars, results, baseline(frame), folder, args.cutoff)
    print(folder)


if __name__ == "__main__":
    main()
