"""R3 + R4: mô phỏng danh mục k mã, đổi ít (kiểu TopkDropout của Qlib), có lớp quản lý rủi ro.

Quy ước:
- Điểm (score) của ngày t biết sau đóng cửa t; lệnh khớp ở giá mở cửa t+1. Bán trước, mua sau
  (tiền bán dùng ngay cho lệnh mua cùng phiên).
- Mỗi `rebalance` phiên xét lại: mã đang giữ còn nằm trong top k × buffer thì giữ, rơi ra thì bán;
  mua mã điểm cao nhất chưa có cho đủ k. Mỗi mã mua với khoảng (giá trị danh mục / k), không cân lại
  tỉ trọng mã đang giữ.
- Mua lô lẻ được (odd_lot=True): số cổ phiếu là số nguyên bất kỳ; phần lẻ (số cổ phiếu chia 100 dư)
  chịu thêm odd_slippage mỗi chiều vì sổ lệnh lô lẻ kém thanh khoản hơn.
- Không mua được khi mã không giao dịch hoặc trần cả phiên (thử mã kế tiếp); không bán được khi không
  giao dịch, sàn cả phiên, hoặc chưa đủ min_hold_days (T+2): giữ lệnh bán sang phiên sau.
- overlay (R4): Series ngày → True/False (có ở trong thị trường). Ngày t là False thì bán hết ở t+1;
  khi trở lại True thì xét lại danh mục ngay.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from src.backtest.screener import Panel
from src.features.build import LIMIT_HIT, PRICE_UNIT


def capped_top(ranked: list, n: int, sector_of: dict, limit: int) -> list:
    """n mã đầu của bảng xếp hạng khi mỗi ngành góp tối đa `limit` mã (mã không rõ ngành không bị giới hạn).
    Dùng làm vùng giữ khi có ràng buộc ngành: mã được mua nhờ ràng buộc không bị bán chỉ vì nằm ngoài top gốc."""
    out, counts = [], {}
    for j in ranked:
        sec = sector_of.get(j)
        if sec is not None and counts.get(sec, 0) >= limit:
            continue
        out.append(j)
        if sec is not None:
            counts[sec] = counts.get(sec, 0) + 1
        if len(out) >= n:
            break
    return out


def simulate_topk(panel: Panel, scores: pd.DataFrame, capital: float, costs: dict, k: int, rebalance: int,
                  buffer: int = 1, odd_lot: bool = True, lot_size: int = 100, odd_slippage: float = 0.002,
                  overlay: pd.Series | None = None, sectors: dict[str, str] | None = None,
                  max_per_sector: int | None = None) -> tuple[pd.Series, pd.DataFrame, dict]:
    """scores: (date, symbol, score) chỉ gồm các dòng được phép mua. Trả về (equity đồng, lệnh, thống kê).

    sectors + max_per_sector (P7): không mua thêm mã thuộc ngành đã có đủ max_per_sector mã đang giữ (mã không
    rõ ngành không bị giới hạn). Không truyền thì hành vi giống hệt bản không ràng buộc."""
    n = len(panel.dates)
    cap = max_per_sector if sectors and max_per_sector else None
    sector_of = {j: (sectors or {}).get(sym) for sym, j in panel.col.items()}

    def sector_full(j, counts):
        return cap is not None and sector_of[j] is not None and counts.get(sector_of[j], 0) >= cap

    def count_sectors(js):
        counts: dict[str, int] = {}
        for x in js:
            if sector_of[x] is not None:
                counts[sector_of[x]] = counts.get(sector_of[x], 0) + 1
        return counts
    buy_cost = costs["fee_per_side"]
    sell_cost = costs["fee_per_side"] + costs["sell_tax"]
    min_hold = costs["min_hold_days"]

    s = scores[scores["symbol"].isin(panel.col)]
    s = s.assign(i=panel.dates.get_indexer(s["date"]), j=s["symbol"].map(panel.col))
    s = s[s["i"] >= 0].sort_values(["i", "score"], ascending=[True, False])
    by_day = s.groupby("i")["j"].apply(list).to_dict()
    in_market = (overlay.reindex(panel.dates).fillna(False).astype(bool).to_numpy()
                 if overlay is not None else np.ones(n, dtype=bool))
    names = {j: sym for sym, j in panel.col.items()}

    def tradable(i, j):
        return not np.isnan(panel.open[i, j]) and panel.volume[i, j] > 0

    def odd_rate(shares):
        return odd_slippage * (shares % lot_size) / shares if odd_lot and shares else 0.0

    cash = float(capital)
    hold: dict[int, dict] = {}
    to_sell: set[int] = set()
    to_buy: list[int] = []
    equity = np.empty(n)
    trades, buy_value, cost_paid, stuck = [], 0.0, 0.0, 0
    last_reb, was_in, positions = -10**9, True, []

    for i in range(n):
        if i > 0:
            for j in sorted(to_sell):
                if j not in hold:
                    to_sell.discard(j)
                    continue
                h = hold[j]
                floor_locked = panel.high[i, j] <= panel.prev_close[i, j] * (1 - LIMIT_HIT)
                if tradable(i, j) and not floor_locked and i - h["entry_i"] >= min_hold:
                    px = panel.open[i, j]
                    gross = h["shares"] * px * PRICE_UNIT
                    rate = sell_cost + odd_rate(h["shares"])
                    cash += gross * (1 - rate)
                    cost_paid += gross * rate
                    trades.append({"symbol": names[j], "entry_date": panel.dates[h["entry_i"]],
                                   "exit_date": panel.dates[i], "net_return": gross * (1 - rate) / h["cost"] - 1})
                    del hold[j]
                    to_sell.discard(j)
                else:
                    stuck += 1
            if to_buy:
                value = cash + sum(h["shares"] * panel.close_ffill[i - 1, j] * PRICE_UNIT for j, h in hold.items())
                target = value / k
                slots = k - len(hold)
                held_sectors = count_sectors(hold) if cap is not None else {}
                for j in to_buy:
                    if slots <= 0:
                        break
                    if j in hold or not tradable(i, j) or panel.low[i, j] >= panel.prev_close[i, j] * (1 + LIMIT_HIT):
                        continue
                    if sector_full(j, held_sectors):
                        continue
                    px = panel.open[i, j] * PRICE_UNIT
                    budget = min(target, cash)
                    shares = int(budget // (px * (1 + buy_cost + odd_slippage)))
                    if not odd_lot:
                        shares = shares // lot_size * lot_size
                    if shares < 1:
                        continue
                    rate = buy_cost + odd_rate(shares)
                    cost = shares * px * (1 + rate)
                    cash -= cost
                    cost_paid += shares * px * rate
                    buy_value += shares * px
                    hold[j] = {"shares": shares, "entry_i": i, "cost": cost}
                    slots -= 1
                    if sector_of[j] is not None and cap is not None:
                        held_sectors[sector_of[j]] = held_sectors.get(sector_of[j], 0) + 1
                to_buy = []

        equity[i] = cash + sum(h["shares"] * panel.close_ffill[i, j] * PRICE_UNIT for j, h in hold.items())
        positions.append(len(hold))

        if not in_market[i]:
            to_sell, to_buy, was_in = set(hold), [], False
            continue
        if (i - last_reb >= rebalance or not was_in) and i in by_day:
            ranked = by_day[i]
            keep = set(capped_top(ranked, k * buffer, sector_of, cap * buffer)) if cap is not None else set(ranked[:k * buffer])
            to_sell |= {j for j in hold if j not in keep}
            remaining = len(hold) - len(to_sell & hold.keys())
            candidates = [j for j in ranked if j not in hold]
            if cap is not None:          # bỏ trước mã thuộc ngành đã đủ trong số mã còn giữ; lúc khớp kiểm tra lại
                staying = count_sectors(set(hold) - to_sell)
                candidates = [j for j in candidates if not sector_full(j, staying)]
            to_buy = candidates[:max(k - remaining, 0) * 3]
            last_reb, was_in = i, True

    eq = pd.Series(equity, index=panel.dates, name="equity")
    years = max((panel.dates[-1] - panel.dates[0]).days / 365.25, 1e-9)
    avg_equity = float(eq.mean())
    stats = {"turnover_per_year": buy_value / avg_equity / years, "costs_per_year": cost_paid / avg_equity / years,
             "avg_positions": float(np.mean(positions)), "stuck_sell_days": stuck,
             "exposure": float(np.mean([p > 0 for p in positions]))}
    return eq, pd.DataFrame(trades, columns=["symbol", "entry_date", "exit_date", "net_return"]), stats


def deflated_sharpe(returns: pd.Series, trial_srs: list[float]) -> float:
    """Deflated Sharpe Ratio (Bailey & López de Prado 2014) cho chuỗi lợi nhuận ngày.

    trial_srs: Sharpe theo ngày (chưa năm hoá) của mọi lần thử, gồm cả lần này. Trả về xác suất
    Sharpe thật > mức Sharpe kỳ vọng lớn nhất khi chỉ có may mắn qua N lần thử.
    """
    from scipy.stats import kurtosis, norm, skew

    r = returns.dropna()
    if len(r) < 3 or r.std() == 0:
        return float("nan")
    sr = r.mean() / r.std()
    n_trials = len(trial_srs)
    emc = 0.5772156649
    if n_trials > 1:
        sd = float(np.std(trial_srs, ddof=1))
        sr0 = sd * ((1 - emc) * norm.ppf(1 - 1 / n_trials) + emc * norm.ppf(1 - 1 / (n_trials * math.e)))
    else:
        sr0 = 0.0
    g3, g4 = skew(r), kurtosis(r, fisher=False)
    denom = math.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-12))
    return float(norm.cdf((sr - sr0) * math.sqrt(len(r) - 1) / denom))
