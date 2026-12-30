"""Run a versioned HOSE model comparison without touching daily trading state."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import ndcg_score

from src.backtest.run import metrics
from src.config import get_path, get_settings
from src.paper.engine import Book, Quote
from src.research.analysis import daily_rank_ic, hac_mean
from src.research.lab_data import cached, demo, prepare
from src.research.lab_models import allocate, forecast
from src.research.portfolio import deflated_sharpe


def apply_event(book: Book, sym: str, bar, calendar: pd.DatetimeIndex, i: int) -> None:
    pos = book.positions[sym]
    if bar.dividend:
        due = calendar.searchsorted(bar.pay_date)
        book.receivables.append((book.session + 1 + int(due - i), pos["shares"] * bar.dividend))
    if bar.split != 1:
        shares = pos["shares"] * bar.split
        if not np.isclose(shares, round(shares), rtol=0, atol=1e-7):
            raise ValueError("Chưa hỗ trợ cổ phiếu phân số sau chia tách")
        pos["shares"] = round(shares)
        pos["last_price"] /= bar.split


def evaluate_signal(pred: pd.DataFrame, name: str, h: int, k: int) -> dict:
    ret = f"ret_fwd_{h}"
    ic = daily_rank_ic(pred, name, ret)
    excess, quality, missing = [], [], 0
    for _, day in pred.groupby("date"):
        top = day.nlargest(k, name)[ret]
        missing += int(top.isna().sum())
        if len(top) == k and top.notna().all():
            excess.append(top.mean() - day[ret].mean())
        known = day.dropna(subset=[ret])
        if len(known) > k:
            quality.append(ndcg_score([known[ret].rank(pct=True).to_numpy()], [known[name].to_numpy()], k=k))
    return dict(
        rank_ic=float(ic.mean()),
        ic_inference=hac_mean(ic, h - 1),
        ndcg=float(np.mean(quality)) if quality else None,
        top_excess=float(np.mean(excess)) if excess else None,
        top_days=len(excess),
        missing_top_labels=missing,
    )


def simulate(pred, name, h, settings, market, quotes, history, optimize=False, *, budget_rule=None, one_lot_exit=False):
    if optimize and budget_rule is not None:
        raise ValueError("Choose one allocation rule")
    capital, k = settings["capital"], settings["k"]
    book = Book(name, capital, k, settings["rebalance"], buffer=2)
    costs = settings["costs"]
    overlay = market.vn30 > market.vn30.rolling(200).mean()
    calendar = market.index[market.index >= pred.date.min()]
    ordered = pred.sort_values(["date", name, "symbol"], ascending=[True, False, True])
    ranks = dict(iter(ordered.groupby("date", sort=False)))
    # Only use matured, previously out-of-sample scores to estimate excess return by decile.
    ret = f"ret_fwd_{h}"
    bins = np.ceil(pred.groupby("date")[name].rank(pct=True) * 10).astype(int)
    excess = pred[ret] - pred.groupby("date")[ret].transform("mean")
    calibration = excess.groupby([pred.date, bins]).mean().unstack().reindex(calendar).shift(h + 1).expanding(30).mean()
    fills, curve = [], []
    stale = 0
    for i, date in enumerate(calendar):
        bars = quotes.get(date, {})
        if i:
            for sym in book.positions:
                if sym in bars:
                    apply_event(book, sym, bars[sym], calendar, i)
                else:
                    stale += 1
            opening = {}
            for sym in set(book.to_buy) | set(book.to_sell):
                if sym in bars:
                    row = bars[sym]
                    capacity = int(row.open_capacity) // 100 * 100
                    # Optimistic sensitivity only. Never relax entry constraints.
                    sell = 100 if one_lot_exit and sym in book.to_sell and 0 < row.open_capacity < 100 else capacity
                    opening[sym] = Quote(row.open, None, None, max(capacity, sell), row.reference, capacity, sell)
            fills.extend(book.fill(str(date.date()), opening, costs))
        nav = book.mark(str(date.date()), {s: bars[s].close for s in book.positions if s in bars})
        curve.append(nav)
        ranked = ranks.get(date)
        symbols = [] if ranked is None else ranked.symbol.tolist()
        due = book.session - book.last_rebalance >= book.rebalance or not book.was_in
        book.decide(symbols, bool(overlay.at[date]))
        if budget_rule is not None and due and book.to_buy:
            book.budgets = budget_rule(book, nav, bars, history.loc[:date].tail(60), costs)
            book.to_buy = list(book.budgets)
        if optimize and due and book.to_buy and ranked is not None:
            # Constrain the optimizer to new slots. Existing buffered positions are left intact.
            remaining = set(book.positions) - set(book.to_sell)
            slots = k - len(remaining)
            selected = book.to_buy[:slots]
            available = nav - sum(
                book.positions[s]["shares"] * book.positions[s]["last_price"] * 1000 for s in remaining
            )
            bucket = dict(zip(ranked.symbol, bins.loc[ranked.index]))
            mu = np.array([calibration.loc[date].get(bucket[s], np.nan) for s in selected])
            past = history.loc[:date].tail(60).reindex(columns=selected)
            book.budgets = {}
            if len(selected) and np.isfinite(mu).all() and past.count().min() >= 30:
                weights = allocate(past, mu, np.zeros(len(selected)), h, costs["fee_per_side"] + costs["open_slippage"])
                book.budgets = dict(zip(selected, available * weights))
                book.to_buy = selected
    equity = pd.Series(curve, index=calendar)
    trades = pd.DataFrame([x for x in fills if x["side"] == "sell"], columns=["net_return"])
    result = metrics(equity, trades)
    result.update(
        costs_vnd=sum(x["fees"] for x in fills),
        blocked_sells=book.blocked,
        stale_marks=stale,
        turnover=sum(x["value"] for x in fills if x["side"] == "buy") / equity.mean(),
    )
    return result, equity, fills


def run(raw: pd.DataFrame, settings: dict, folder: Path, source: str) -> dict:
    horizons = settings["horizons"]
    frame, bars, market = prepare(raw, horizons, settings["min_value"], proxy=source == "PROXY")
    history = frame.pivot(index="date", columns="symbol", values="ret_1").reindex(market.index)
    quotes = {d: {r.symbol: r for r in day.itertuples()} for d, day in bars.groupby("date")}
    trial_rows, curves, folds = [], {}, {}
    trades: list[dict] = []
    folder.mkdir(parents=True, exist_ok=False)
    for h in horizons:
        pred, folds[str(h)] = forecast(frame, h, settings["years"], settings["seeds"], settings["k"])
        names = list(pred.columns[3:])
        pred["random"] = np.random.default_rng(2026).random(len(pred))
        pred.to_parquet(folder / f"predictions_{h}.parquet", index=False)
        for name in [*names, "random"]:
            signal = evaluate_signal(pred, name, h, settings["k"])
            for optimized in [False, True] if name == "ensemble" else [False]:
                label = f"{name}_{h}" + ("_allocated" if optimized else "")
                stats, eq, orders = simulate(pred, name, h, settings, market, quotes, history, optimized)
                curves[label] = eq
                trades.extend(dict(strategy=label, **order) for order in orders)
                trial_rows.append(dict(strategy=label, **stats, **signal))
    nav = pd.DataFrame(curves)
    if nav.isna().any().any():
        raise ValueError("Ngày bắt đầu các mô hình khác nhau")
    returns = nav.pct_change().dropna()
    srs = (returns.mean() / returns.std().replace(0, np.nan)).fillna(0).tolist()
    ref = market.vn30.reindex(nav.index)
    for row in trial_rows:
        r = returns[row["strategy"]]
        row["dsr_run_only"] = deflated_sharpe(r, srs)
        delta = r - ref.pct_change().dropna()
        row["excess_daily"] = {"mean": float(delta.mean()), **hac_mean(delta, max(horizons) - 1)}
    nav["VN30"] = settings["capital"] * ref / ref.iloc[0]
    nav.to_csv(folder / "equity.csv")
    pd.DataFrame(
        trades,
        columns=["strategy", "date", "symbol", "side", "shares", "price", "value", "fees", "net_return", "entry_date"],
    ).to_csv(folder / "fills.csv", index=False)
    report = dict(
        source=source,
        settings=settings,
        folds=folds,
        rows=len(frame),
        symbols=frame.symbol.nunique(),
        fingerprint=hashlib.sha256(pd.util.hash_pandas_object(bars).to_numpy().tobytes()).hexdigest(),
        start=str(nav.index.min().date()),
        end=str(nav.index.max().date()),
        vn30_return=float(ref.iloc[-1] / ref.iloc[0] - 1),
        trials=trial_rows,
    )
    clean = json.loads(json.dumps(report, default=float), parse_constant=lambda _: None)
    (folder / "report.json").write_text(
        json.dumps(clean, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf8"
    )
    return clean


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--input", type=Path)
    mode.add_argument("--cached", action="store_true", help="Exploratory only: adjusted KBS/VCI")
    parser.add_argument("--capital", type=int, default=10_000_000)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--horizons", nargs="+", type=int, default=[10, 20, 60])
    args = parser.parse_args()
    if args.capital <= 0 or args.k < 1 or min(args.horizons) < 3 or len(set(args.horizons)) != len(args.horizons):
        parser.error("Kiểm tra vốn, k và các kỳ dự báo (>=3, không trùng)")
    s = get_settings()
    settings = dict(
        capital=args.capital,
        k=args.k,
        horizons=args.horizons,
        rebalance=10,
        costs=s["costs"],
        seeds=[1] if args.demo else s["paper"]["model_seeds"],
        years=1 if args.demo else s["validation"]["train_years"],
        min_value=s["universe"]["min_avg_value_20d"],
    )
    if args.cached:
        source, raw = "PROXY", cached(s)
    elif args.demo:
        source, raw = "DEMO", demo()
    else:
        source, raw = "LOCAL", pd.read_parquet(args.input)
    out = get_path("reports") / "lab" / (source + "_" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f"))
    result = run(raw, settings, out, source)
    print(source, out, len(result["trials"]), "trials")


if __name__ == "__main__":
    main()
