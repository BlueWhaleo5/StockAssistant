"""P24. Freeze orders at close. Fill only those orders at the next opening."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from src.backtest.run import metrics
from src.features.build import LIMIT_HIT
from src.paper.engine import Book, Quote
from src.research.robustness import settings

LOT = 100
KEY = ["date", "symbol"]


@dataclass(frozen=True)
class Rule:
    committed: bool = True
    participation: float = 0.01
    median: bool = False
    extra_bps: float = 0
    gate: str = ""
    risk: str = ""


def scenarios():
    return {
        "baseline": Rule(committed=False),
        "commit": Rule(),
        "median": Rule(median=True),
        "thin": Rule(participation=0.001),
        "cost": Rule(extra_bps=20),
        "stress": Rule(participation=0.001, median=True, extra_bps=20),
    }


def tape(bars, start, auction: Path | None = None):
    if not (bars.split.eq(1).all() and bars.dividend.eq(0).all()) or bars.duplicated(KEY).any():
        raise ValueError("Expected unique adjusted bars")
    d = bars.sort_values(KEY).copy()
    market = d.drop_duplicates("date").set_index("date")[["vn30", "vnindex"]]
    market["active"] = market.vn30 > market.vn30.rolling(200).mean()
    market["vol"] = market.vn30.pct_change().rolling(20).std() * np.sqrt(250)
    g = d.groupby("symbol").volume
    d["med"] = g.transform(lambda s: s.rolling(20).median()).fillna(0)
    d["prev_med"] = d.groupby("symbol").med.shift().fillna(0)
    d = d[d.date >= start].copy()
    d["bid_cap"] = d["ask_cap"] = -1
    if auction:
        # Provider-supplied fill capacities, not total auction volume. No silent proxy fallback.
        a = pd.read_parquet(auction, columns=KEY + ["price", "bid_cap", "ask_cap"])
        d = d.drop(columns=["bid_cap", "ask_cap"]).merge(a, on=KEY, how="left", validate="1:1")
        caps = d[["bid_cap", "ask_cap"]].to_numpy(float)
        if (
            not np.isfinite(caps).all()
            or (caps < 0).any()
            or (caps % 1 != 0).any()
            or (caps > d.volume.to_numpy()[:, None]).any()
            or not np.allclose(
                d.loc[caps.max(axis=1) > 0, "price"], d.loc[caps.max(axis=1) > 0, "open"], rtol=0, atol=1e-6
            )
        ):
            raise ValueError("Incomplete auction coverage, bad caps or inconsistent adjusted price")
    cols = KEY + [
        "open",
        "close",
        "reference",
        "volume",
        "open_capacity",
        "prev_med",
        "bid_cap",
        "ask_cap",
    ]
    quotes = {date: {r.symbol: r for r in day.itertuples(index=False)} for date, day in d[cols].groupby("date")}
    return market.loc[start:], quotes


def lots(x):
    return int(x // LOT) * LOT


def plan(book, day, rule, costs, scale):
    """Only spend settled funds and amounts already scheduled to settle by next open."""
    funds = book.cash + sum(x for due, x in book.receivables if due <= book.session + 1)
    budget = book.equity() / book.k * scale
    slots = book.k - len(set(book.positions) - set(book.to_sell))
    orders = {}
    for symbol in book.to_buy:
        if len(orders) >= slots:
            break
        row = day.get(symbol)
        if row is None or row.close <= 0 or row.volume <= 0:
            continue
        reserve = (
            row.close * 1000 * 1.07 * (1 + costs["fee_per_side"] + costs["open_slippage"] + rule.extra_bps / 10000)
        )
        size = lots(min(funds, budget) / reserve)
        if size:
            size = min(size, 500000)
            orders[symbol] = size
            funds -= size * reserve
    return orders


def offer(row, side, qty, rule):
    if row is None:
        return None, "missing"
    if row.volume <= 0 or not np.isfinite(row.open) or row.open <= 0:
        return None, "no_trade"
    if row.open >= row.reference * (1 + LIMIT_HIT) if side == "buy" else row.open <= row.reference * (1 - LIMIT_HIT):
        return None, "limit_proxy"
    if not rule.committed:
        cap = lots(row.open_capacity)
    elif row.bid_cap >= 0:
        cap = lots(row.bid_cap if side == "buy" else row.ask_cap)
    else:
        # The EOD flag marks a day with no trades. Do not size from today's total volume.
        cap = lots(
            row.prev_med * rule.participation if rule.median else row.open_capacity * (rule.participation / 0.01)
        )
    if not cap:
        return None, "below_lot"
    cap = min(cap, qty, 500000) if rule.committed else cap
    return Quote(row.open, None, None, cap, row.reference, cap, cap, rule.extra_bps / 10000), "available"


def ranks_for(pred, name):
    ordered = pred.sort_values(["date", name, "symbol"], ascending=[True, False, True])
    return ordered.groupby("date").symbol.agg(list).to_dict()


def replay(k, rule, market, quotes, ranks, allowed=None, exclude=(), *, exit_policy=None, allocator=None, initial=None):
    cfg = settings(k)
    if initial is not None:
        if not np.isfinite(initial) or initial <= 0:
            raise ValueError("Invalid initial cash")
        cfg["capital"] = initial
    costs = cfg["costs"]
    book = Book("trial", cfg["capital"], k, cfg["rebalance"])
    if allocator is not None:
        if not rule.committed:
            raise ValueError("Allocator requires committed orders")
        book.lot_size = allocator.lot
    orders: dict[str, int] = {}
    journal, fills, attempts = [], [], []
    waiting = []
    cooldown = 0
    history = []
    for date, m in zip(market.index, market.itertuples()):
        day = quotes[date]
        key = str(date.date())
        if book.last_date:
            opening = {}
            requested = {}
            for s in sorted(set(book.to_buy) | set(book.to_sell)):
                side = "sell" if s in book.to_sell else "buy"
                qty = book.positions[s]["shares"] if side == "sell" else orders.get(s, 0)
                quote, why = offer(day.get(s), side, qty, rule)
                opening[s] = quote
                requested[s] = (side, qty, why)
            tx = book.fill(key, opening, costs)
            fills.extend(tx)
            actual = {x["symbol"]: x["shares"] for x in tx}
            for s, (side, qty, why) in requested.items():
                filled = actual.get(s, 0)
                if why == "available":
                    why = ("partial" if filled < qty else "filled") if filled else "book_constraint"
                attempts.append(
                    dict(
                        signal=book.last_date,
                        date=key,
                        symbol=s,
                        side=side,
                        requested=qty if rule.committed or side == "sell" else None,
                        filled=filled,
                        reason=why,
                    )
                )
        nav = book.mark(key, {s: day[s].close for s in book.positions if s in day})
        if book.cash < -0.01 or len(book.positions) > k:
            raise ValueError("Funding or position limit breached")
        history.append(nav)
        draw = 1 - nav / max(history[-126:])
        stop = rule.risk in ("stop", "both")
        if stop and draw >= 0.10 and not cooldown:
            cooldown = 20
        active = bool(m.active and not cooldown)
        scale = min(1.0, 0.15 / max(m.vol, 0.001)) if rule.risk in ("vol", "both") else 1.0
        if not np.isfinite(scale):
            scale = 1.0
        if date not in ranks:
            raise ValueError("Missing forecast session")
        ranked = [s for s in ranks[date] if s not in exclude]
        due = book.session - book.last_rebalance >= book.rebalance or not book.was_in
        if exit_policy is None:
            book.decide(ranked, active)
        else:
            due = exit_policy.decide(book, date, ranked, active, due)
        if rule.committed:
            if not active:
                waiting = []
            elif due:
                waiting = list(book.to_buy) if allocator is None else allocator.pool(book, ranked)
            # Retry from the previous rebalance only while waiting for settlement.
            book.to_buy = [
                s for s in waiting if s not in book.positions and (not rule.gate or s in allowed.get(date, set()))
            ]
            orders = (plan if allocator is None else allocator.plan)(book, day, rule, costs, scale)
            waiting = waiting if book.receivables or book.to_sell else []
            book.to_buy = list(orders)
            book.budgets = {s: nav for s in orders}
        journal.append(
            dict(
                date=key,
                nav=nav,
                cash=book.cash,
                positions=len(book.positions),
                stale=sum(s not in day for s in book.positions),
                cooldown=cooldown,
                scale=scale,
                queued=sum(orders.values()),
                buy_plan=json.dumps(orders, sort_keys=True) if rule.committed else None,
                sell_plan=json.dumps({s: int(book.positions[s]["shares"]) for s in book.to_sell}, sort_keys=True),
                pending_sales=len(book.to_sell),
            )
        )
        cooldown = max(0, cooldown - 1)
    eq = pd.Series(history, index=market.index)
    closed = pd.DataFrame([t for t in fills if t["side"] == "sell"], columns=["net_return"])
    summary = metrics(eq, closed)
    summary.update(
        active=np.mean([r["positions"] > 0 for r in journal]),
        blocked=book.blocked,
        fees=sum(t["fees"] for t in fills),
        fills=len(fills),
        cooldown_days=sum(r["cooldown"] > 0 for r in journal),
    )
    return summary, eq / cfg["capital"], journal, fills, attempts, book
