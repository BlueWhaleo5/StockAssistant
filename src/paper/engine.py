"""Sổ lệnh ảo (paper trading): cùng luật với simulate_topk của nghiên cứu, nhưng chạy từng phiên và lưu trạng thái.

Mỗi phiên t (sau khi có giá đóng cửa t):
1. fill(t):   khớp lệnh đã đặt ở phiên trước tại giá mở cửa t — bán trước, mua sau.
2. mark(t):   định giá danh mục theo giá đóng cửa t.
3. decide(t): đặt lệnh cho phiên sau (bán mã rơi khỏi top k × đệm; danh sách mua theo thứ hạng).

Luật khớp giống hệt src/research/portfolio.py (có test đối chiếu): không mua mã không giao dịch hoặc
trần cả phiên; không bán mã không giao dịch, sàn cả phiên hoặc chưa đủ T+2 (giữ lệnh sang phiên sau);
mỗi mã mua khoảng (giá trị danh mục / k); phí mua, phí + thuế bán; lô chẵn hoặc lô lẻ có trượt giá.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from src.features.build import LIMIT_HIT, PRICE_UNIT


@dataclass
class Quote:
    """Giá của một mã trong một phiên. open = None nghĩa là không có giao dịch."""
    open: float | None
    high: float | None
    low: float | None
    volume: float
    prev_close: float | None


@dataclass
class Book:
    name: str
    capital: float
    k: int
    rebalance: int
    buffer: int = 2
    lot_size: int = 100
    odd_lot: bool = False
    odd_slippage: float = 0.0
    cash: float = 0.0
    session: int = 0                          # số phiên đã xử lý
    last_rebalance: int = -10**9
    was_in: bool = True
    last_date: str | None = None
    positions: dict = field(default_factory=dict)   # mã → {shares, entry_session, entry_date, cost, last_price}
    to_sell: list = field(default_factory=list)
    to_buy: list = field(default_factory=list)

    def __post_init__(self):
        if not self.cash and not self.positions:
            self.cash = float(self.capital)

    # ------------------------------------------------------------------ lưu trạng thái
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Book:
        return cls(**d)

    # ------------------------------------------------------------------ một phiên
    def _odd_rate(self, shares: int) -> float:
        return self.odd_slippage * (shares % self.lot_size) / shares if self.odd_lot and shares else 0.0

    def fill(self, date: str, quotes: dict[str, Quote], costs: dict) -> list[dict]:
        """Khớp lệnh chờ tại giá mở cửa của phiên `date`. Trả về danh sách lệnh đã khớp."""
        self.session += 1
        fills = []
        sell_cost = costs["fee_per_side"] + costs["sell_tax"]
        for sym in sorted(self.to_sell):
            pos = self.positions.get(sym)
            if pos is None:
                self.to_sell.remove(sym)
                continue
            q = quotes.get(sym)
            tradable = q is not None and q.open is not None and q.volume > 0
            floor_locked = (tradable and q is not None and q.prev_close is not None and q.high is not None
                            and q.high <= q.prev_close * (1 - LIMIT_HIT))
            if tradable and not floor_locked and self.session - pos["entry_session"] >= costs["min_hold_days"]:
                assert q is not None and q.open is not None      # bảo đảm bởi tradable
                gross = pos["shares"] * q.open * PRICE_UNIT
                rate = sell_cost + self._odd_rate(pos["shares"])
                self.cash += gross * (1 - rate)
                fills.append({"date": date, "symbol": sym, "side": "sell", "shares": pos["shares"], "price": q.open,
                              "value": gross, "fees": gross * rate, "net_return": gross * (1 - rate) / pos["cost"] - 1,
                              "entry_date": pos["entry_date"]})
                del self.positions[sym]
                self.to_sell.remove(sym)
        if self.to_buy:
            value = self.cash + sum(p["shares"] * p["last_price"] * PRICE_UNIT for p in self.positions.values())
            target = value / self.k
            slots = self.k - len(self.positions)
            buy_cost = costs["fee_per_side"]
            for sym in self.to_buy:
                if slots <= 0:
                    break
                q = quotes.get(sym)
                if sym in self.positions or q is None or q.open is None or q.volume <= 0:
                    continue
                if q.prev_close is not None and q.low is not None and q.low >= q.prev_close * (1 + LIMIT_HIT):
                    continue
                px = q.open * PRICE_UNIT
                shares = int(min(target, self.cash) // (px * (1 + buy_cost + self.odd_slippage)))
                if not self.odd_lot:
                    shares = shares // self.lot_size * self.lot_size
                if shares < 1:
                    continue
                rate = buy_cost + self._odd_rate(shares)
                cost = shares * px * (1 + rate)
                self.cash -= cost
                self.positions[sym] = {"shares": shares, "entry_session": self.session, "entry_date": date,
                                       "cost": cost, "last_price": q.open}
                fills.append({"date": date, "symbol": sym, "side": "buy", "shares": shares, "price": q.open,
                              "value": shares * px, "fees": shares * px * rate, "net_return": None, "entry_date": date})
                slots -= 1
            self.to_buy = []
        return fills

    def mark(self, date: str, closes: dict[str, float]) -> float:
        """Định giá theo giá đóng cửa; mã không có giá hôm nay giữ giá gần nhất."""
        for sym, pos in self.positions.items():
            if closes.get(sym) is not None:
                pos["last_price"] = closes[sym]
        self.last_date = date
        return self.equity()

    def equity(self) -> float:
        return self.cash + sum(p["shares"] * p["last_price"] * PRICE_UNIT for p in self.positions.values())

    def decide(self, ranked: list[str], in_market: bool) -> None:
        """Đặt lệnh cho phiên sau. ranked: mã được phép mua, điểm cao trước."""
        if not in_market:
            self.to_sell = sorted(set(self.to_sell) | set(self.positions))
            self.to_buy = []
            self.was_in = False
            return
        if (self.session - self.last_rebalance >= self.rebalance or not self.was_in) and ranked:
            keep = set(ranked[:self.k * self.buffer])
            self.to_sell = sorted(set(self.to_sell) | {s for s in self.positions if s not in keep})
            remaining = len(self.positions) - len(set(self.to_sell) & set(self.positions))
            self.to_buy = [s for s in ranked if s not in self.positions][:max(self.k - remaining, 0) * 3]
            self.last_rebalance = self.session
            self.was_in = True
