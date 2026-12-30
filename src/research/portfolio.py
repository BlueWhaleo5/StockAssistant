"""R3 + R4: mô phỏng danh mục k mã, đổi ít (kiểu TopkDropout của Qlib), có lớp quản lý rủi ro.

Quy ước:
- Điểm (score) của ngày t biết sau đóng cửa t; lệnh khớp ở giá mở cửa t+1. Bán trước, mua sau
  (tiền bán chờ cash_delay phiên).
- Mỗi `rebalance` phiên xét lại: mã đang giữ còn nằm trong top k × buffer thì giữ, rơi ra thì bán;
  mua mã điểm cao nhất chưa có cho đủ k. Mỗi mã mua với khoảng (giá trị danh mục / k), không cân lại
  tỉ trọng mã đang giữ.
- Mua lô lẻ được (odd_lot=True): số cổ phiếu là số nguyên bất kỳ; phần lẻ (số cổ phiếu chia 100 dư)
  chịu thêm odd_slippage mỗi chiều vì sổ lệnh lô lẻ kém thanh khoản hơn.
- Không mua được khi mã không giao dịch hoặc mở sát trần (thử mã kế tiếp); không bán được khi không
  giao dịch, mở sát sàn, hoặc chưa đủ min_hold_days (T+2): giữ lệnh bán sang phiên sau.
- overlay (R4): Series ngày → True/False (có ở trong thị trường). Ngày t là False thì bán hết ở t+1;
  khi trở lại True thì xét lại danh mục ngay.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from src.backtest.screener import Panel
from src.paper.engine import Book, Quote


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
    book = Book("research", capital, k, rebalance, buffer, lot_size, odd_lot, odd_slippage)
    valid = scores[scores["symbol"].isin(panel.col)].dropna(subset=["score"])
    by_day = valid.sort_values(["date", "score"], ascending=[True, False]).groupby("date")["symbol"].agg(list).to_dict()
    in_market = overlay.reindex(panel.dates).fillna(False) if overlay is not None else None
    equity, positions, trades = [], [], []
    cost_paid = buy_value = 0.0
    for i, day in enumerate(panel.dates):
        if i:
            quotes = {}
            for sym in set(book.to_sell) | set(book.to_buy):
                j = panel.col[sym]
                quotes[sym] = Quote(panel.open[i, j], None, None, panel.volume[i, j], panel.prev_close[i, j])
            for fill in book.fill(str(day.date()), quotes, costs, sectors, max_per_sector):
                cost_paid += fill["fees"]
                if fill["side"] == "buy":
                    buy_value += fill["value"]
                else:
                    trades.append({"symbol": fill["symbol"], "entry_date": pd.Timestamp(fill["entry_date"]),
                                   "exit_date": day, "net_return": fill["net_return"]})
        closes = {sym: panel.close_ffill[i, panel.col[sym]] for sym in book.positions}
        equity.append(book.mark(str(day.date()), closes))
        positions.append(len(book.positions))
        book.decide(by_day.get(day, []), in_market is None or bool(in_market.iloc[i]), sectors, max_per_sector)
    stuck = book.blocked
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
