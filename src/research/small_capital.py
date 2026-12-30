"""P36. Board-lot affordability at decision time, with the original P24 reserve."""

import numpy as np


class LotPlanner:
    def __init__(self, mode):
        if mode not in ("wide", "fit", "unit"):
            raise ValueError("Unknown allocation")
        self.mode = mode
        self.lot = 1 if mode == "unit" else 100
        self.decisions = 0
        self.missed = 0
        self.top_unaffordable = 0
        self.picked = []

    def pool(self, book, ranked):
        if self.mode == "unit":
            return list(book.to_buy)
        return [s for s in ranked if s not in book.positions][:15] if book.to_buy else []

    def plan(self, book, day, rule, costs, scale):
        available = book.cash + sum(x for due, x in book.receivables if due <= book.session + 1)
        budget = book.equity() / book.k * scale
        slots = book.k - len(set(book.positions) - set(book.to_sell))
        if not book.to_buy or slots <= 0 or budget <= 0:
            return {}
        funds = available
        options = []
        for rank, s in enumerate(book.to_buy):
            bar = day.get(s)
            if bar is None or not np.isfinite(bar.close) or bar.close <= 0 or bar.volume <= 0:
                continue
            price = (
                bar.close * 1000 * 1.07 * (1 + costs["fee_per_side"] + costs["open_slippage"] + rule.extra_bps / 10000)
            )
            options.append((rank, s, price * self.lot))
        self.decisions += 1
        if options and options[0][2] > budget:
            self.top_unaffordable += 1
        orders = {}
        while slots > 0 and options:
            limit = min(funds, budget)
            feasible = []
            for rank, s, price in options:
                count = min(int(limit // price), 500000 // self.lot)
                if count:
                    use = count * price
                    utility = use / limit - 0.05 * rank if self.mode == "fit" else -rank
                    feasible.append((utility, -rank, s, count, use))
            if not feasible:
                break
            _, neg, s, count, use = max(feasible)
            self.picked.append(1 - neg)
            orders[s] = count * self.lot
            funds -= use
            slots -= 1
            options = [o for o in options if o[1] != s]
        self.missed += int(not orders)
        return orders
