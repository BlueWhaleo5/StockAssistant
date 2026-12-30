"""Isolated, resumable, end-of-day shadow portfolios. Never submits a real order."""

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

from src.paper.engine import Book, Quote
from src.research.robustness import settings


@dataclass(frozen=True)
class Policy:
    score: str
    gate: str = ""
    friction: bool = False
    optimize: bool = False


def policies(k):
    base = "ridge" if k == 1 else "ensemble"
    return {
        "baseline": Policy(base),
        "ready": Policy(base, "ready"),
        "agree": Policy(base, "agree"),
        "matched": Policy(base, "matched"),
        "confidence": Policy(base, "accept"),
        "selected": Policy("selected"),
        "alternate": Policy("ensemble" if k == 1 else "ridge"),
        "dynamic": Policy("dynamic"),
        "friction": Policy(base, friction=True),
        "allocation": Policy(base, optimize=True),
        "combined": Policy("adaptive", "accept", True, True),
        "without_gate": Policy("adaptive", "", True, True),
    }


def opening_quote(row, book, symbol, friction):
    cap = int(row.open_capacity) // 100 * 100
    extra = 0.0
    if friction:
        # The existing cap is 1% of lagged 20-day volume. Restrict to 0.1%.
        adv = float(row.open_capacity) * 100
        cap = int(adv * 0.001) // 100 * 100
        desired = (
            book.positions[symbol]["shares"]
            if symbol in book.positions
            else (book.budgets.get(symbol, book.equity() / book.k) / (row.reference * 1000))
        )
        extra = min(0.01, 0.0005 + 0.5 * row.lag_vol * np.sqrt(min(desired, cap) / max(adv, 1)))
    return Quote(row.open, None, None, cap, row.reference, cap, cap, float(extra))


def risk_budget(book, nav, past):
    """At each rebalance estimate covariance again, with existing positions fixed."""
    held = sorted(set(book.positions) - set(book.to_sell))
    new = book.to_buy[: book.k - len(held)]
    if not new:
        return {}
    returns = past.reindex(columns=held + new)
    if len(returns) < 40 or returns.count().min() < 30:
        return {s: nav / book.k for s in book.to_buy}
    cov = LedoitWolf().fit(returns.fillna(0)).covariance_ * 250
    fixed = np.array([book.positions[s]["last_price"] * book.positions[s]["shares"] * 1000 / nav for s in held])
    free = max(0.0, 1 - fixed.sum())
    limit = 1 if book.k == 1 else 0.35
    start = np.full(len(new), min(limit, free / len(new)))

    def variance(w):
        all_w = np.r_[fixed, w]
        return float(all_w @ cov @ all_w)

    result = minimize(
        lambda w: variance(w) + 0.02 * ((w - start) ** 2).sum(),
        start,
        method="SLSQP",
        bounds=[(0, limit)] * len(new),
        constraints=[dict(type="eq", fun=lambda w: w.sum() - start.sum())],
    )
    w = result.x if result.success and np.isfinite(result.x).all() else start
    # Scale only new trades. Locked holdings can keep realized risk above target.
    if variance(w) > 0.25**2:
        lo, hi = 0.0, 1.0
        for _ in range(20):
            mid = (lo + hi) / 2
            if variance(mid * w) <= 0.25**2:
                lo = mid
            else:
                hi = mid
        w = w * lo
    return dict(zip(new, (nav * w).tolist()))


def step(book, policy, date, bars, ranking, allowed, in_market, past):
    cfg = settings(book.k)
    fills = []
    stale = blocked = 0
    if book.last_date is not None:
        if date <= book.last_date:
            raise ValueError("Out of order session")
        stale = sum(s not in bars for s in book.positions)
        opening = {
            s: opening_quote(bars[s], book, s, policy.friction)
            for s in set(book.to_buy) | set(book.to_sell)
            if s in bars
        }
        blocked = sum(q.volume == 0 for q in opening.values())
        fills = book.fill(date, opening, cfg["costs"])
    nav = book.mark(date, {s: bars[s].close for s in book.positions if s in bars})
    due = book.session - book.last_rebalance >= book.rebalance or not book.was_in
    book.decide(ranking, in_market)
    proposed = refused = 0
    if due and book.to_buy:
        book.budgets = {}
        proposed = len(book.to_buy)
        if policy.gate:
            book.to_buy = [s for s in book.to_buy if s in allowed]
        refused = proposed - len(book.to_buy)
        if policy.optimize and book.to_buy:
            book.budgets = risk_budget(book, nav, past)
            book.to_buy = list(book.budgets)
    row = dict(
        date=date,
        strategy=book.name,
        nav=nav,
        cash=book.cash,
        positions=len(book.positions),
        proposed=proposed,
        refused=refused,
        stale=stale,
        zero_capacity=blocked,
        blocked_sells=book.blocked,
    )
    return row, fills


class ShadowPool:
    """One atomic checkpoint for all books, separate from the production database."""

    def __init__(self, path: Path, experiment: str):
        path.parent.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS shadow_days(day TEXT PRIMARY KEY, experiment TEXT, states TEXT, journal TEXT, trades TEXT);
        """)
        record = self.db.execute("SELECT day,experiment,states FROM shadow_days ORDER BY day DESC LIMIT 1").fetchone()
        if record and record[1] != experiment:
            self.db.close()
            raise ValueError("Different experiment")
        self.experiment = experiment
        self.last = record[0] if record else None
        self.rules = {f"{key}_k{k}": (k, p) for k in (1, 5) for key, p in policies(k).items()}
        self.books = {name: Book(name, settings(k)["capital"], k, 10) for name, (k, _) in self.rules.items()}
        if record:
            self.books = {n: Book.from_dict(s) for n, s in json.loads(record[2]).items()}
            if set(self.books) != set(self.rules):
                raise ValueError("Different book definitions")

    def advance(self, day, previous, bars, ranks, allowed, active, past):
        if day == self.last:
            return
        if self.last != previous or (self.last and day < self.last):
            raise ValueError("Non-contiguous shadow replay")
        books = {n: Book.from_dict(b.to_dict()) for n, b in self.books.items()}
        journal, fills = [], []
        for n, (_k, policy) in self.rules.items():
            valid = allowed[(policy.score, policy.gate)] if policy.gate else None
            row, orders = step(books[n], policy, day, bars, ranks[policy.score], valid, active, past)
            journal.append(row)
            fills.extend(dict(strategy=n, **x) for x in orders)
        states = {n: b.to_dict() for n, b in books.items()}

        def encode(obj):
            return json.dumps(obj, allow_nan=False, default=lambda x: x.item())

        with self.db:
            self.db.execute(
                "INSERT INTO shadow_days VALUES(?,?,?,?,?)",
                (day, self.experiment, encode(states), encode(journal), encode(fills)),
            )
        self.last, self.books = day, books

    def export(self):
        data = self.db.execute("SELECT journal,trades FROM shadow_days ORDER BY day").fetchall()
        journal = pd.DataFrame([r for a, _ in data for r in json.loads(a)])
        trades = pd.DataFrame(
            [r for _, b in data for r in json.loads(b)],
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
        )
        return journal, trades

    def close(self):
        self.db.close()
