"""P30/P32. Alternative exits on the P24 clock, without any changes to fills."""

from dataclasses import dataclass

import numpy as np

from src.research.robustness import settings

STYLES = ("commit", "fixed5", "fixed10", "fixed20", "fixed40", "adaptive", "buffer4", "cost", "adaptive_cost")
BANDS = (1, 2, 4, 6)


def edge_table(data, score, k, calendar):
    """Average 10-session gross returns by contemporaneous rank band, with a settlement-safe lag."""
    ranks = data.groupby("date")[score].rank(ascending=False, method="first")
    bucket = np.searchsorted(np.array(BANDS) * k, ranks)
    daily = data.ret_fwd_10.groupby([data.date, bucket]).mean().unstack().reindex(index=calendar, columns=range(5))
    past = daily.shift(11).rolling(252, min_periods=63)
    # Shrink the cross-sectional spread to avoid financing churn with noisy estimates.
    return past.mean().sub(past.mean().mean(axis=1), axis=0) * 0.5


def target_age(rank, k):
    return 40 if rank <= k else 20 if rank <= 2 * k else 10


@dataclass
class ExitPolicy:
    style: str
    k: int
    edges: dict
    extra_bps: float = 0
    saved: int = 0
    evaluated: int = 0

    def __post_init__(self):
        if self.style not in STYLES:
            raise ValueError("Unknown exit policy")

    @property
    def threshold(self):
        costs = settings(self.k)["costs"]
        return 2 * (costs["fee_per_side"] + costs["open_slippage"] + self.extra_bps / 10000) + costs["sell_tax"]

    def decide(self, book, date, ranked, active, due):
        """Return whether to rebuild the buy list. Old pending sales are irrevocable."""
        if not active or self.style == "commit":
            book.decide(ranked, active)
            return due
        if self.style == "buffer4":
            book.buffer = 4
            book.decide(ranked, active)
            return due
        rank = {s: i + 1 for i, s in enumerate(ranked)}
        held = set(book.positions) - set(book.to_sell)
        time_based = self.style.startswith(("fixed", "adaptive"))
        expired = set()
        if time_based:
            for s in held:
                age = book.session + 1 - book.positions[s]["entry_session"]
                limit = (
                    int(self.style[5:]) if self.style.startswith("fixed") else target_age(rank.get(s, np.inf), self.k)
                )
                if age >= limit:
                    expired.add(s)
            if not due and not expired:
                return False
            keep = held - expired
        else:
            if not due:
                return False
            keep = {s for s in held if rank.get(s, np.inf) <= 2 * self.k}
        if self.style in ("cost", "adaptive_cost"):
            # Pair the weakest holding with the strongest challenger after existing vacancies.
            candidates = [s for s in ranked if s not in book.positions][self.k - len(held) :]
            edge = self.edges.get(date, ())
            for idx, s in enumerate(sorted(held - keep, key=lambda t: (-rank.get(t, np.inf), t))):
                pos = rank.get(s, np.inf)
                age = book.session + 1 - book.positions[s]["entry_session"]
                if pos > 6 * self.k or idx >= len(candidates) or len(edge) != 5 or (time_based and age >= 40):
                    continue
                a, b = np.searchsorted(np.array(BANDS) * self.k, [rank[candidates[idx]], pos])
                gain = edge[a] - edge[b]
                if np.isfinite(gain):
                    self.evaluated += 1
                    if gain <= self.threshold:
                        self.saved += 1
                        keep.add(s)
        # Rebuild only at a scheduled review or a time-triggered exit.
        if not due and keep == held:
            return False
        book.to_sell = sorted(set(book.to_sell) | (held - keep))
        book.to_buy = [s for s in ranked if s not in book.positions][: 3 * (self.k - len(keep))]
        book.last_rebalance = book.session
        book.was_in = True
        return True
