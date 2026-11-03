"""Giai đoạn 2.5: backtest giả thuyết "theo dõi đột biến" bằng quy tắc, chưa dùng mô hình.

Chạy: python -m src.backtest.screener
Đầu ra: reports/screener_backtest.json và bảng so sánh in ra màn hình.

Mô phỏng (một vị thế, tính bằng tiền thật):
- Vốn capital.amount, mua theo lô capital.lot_size, phần tiền lẻ để không.
- Tín hiệu ngày t (sau đóng cửa) → mua ở giá mở cửa phiên t+1, chọn ứng viên xếp hạng cao nhất
  còn mua được. Không mua được khi mã không giao dịch phiên đó, trần cả phiên (giá thấp nhất vẫn
  ≥ +6,5%, không có người bán) hoặc không đủ tiền cho một lô; khi đó thử ứng viên kế tiếp.
- Giữ ít nhất hold_days phiên (không dưới min_hold_days, T+2) rồi bán ở giá mở cửa. Không bán được
  khi mã không giao dịch hoặc sàn cả phiên (giá cao nhất vẫn ≤ −6,5%, không có người mua): dời sang
  phiên sau và đếm là kẹt.
- Bán và mua mã mới có thể trong cùng một phiên (bán ở giá mở cửa, tiền dùng ngay).
- Mua trừ fee_per_side; bán trừ fee_per_side + sell_tax. Vị thế còn mở ở phiên cuối đóng ở giá đóng cửa.

Hạn chế: giá quá khứ đã điều chỉnh cổ tức nên số lô mua được là gần đúng; danh sách mã chỉ gồm mã
đang niêm yết (sai lệch sống sót); trạng thái cảnh báo/kiểm soát không có lịch sử nên không lọc.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.backtest.run import metrics
from src.config import get_path, get_settings
from src.features.build import LIMIT_HIT, PRICE_UNIT
from src.screener.scan import is_safe, safety_checks, scan_frame
from src.utils.logging import get_logger

log = get_logger(__name__)
CHASE_GAP = 0.03       # mở cửa phiên mua cao hơn đóng cửa ngày tín hiệu trên 3% thì coi là mua đuổi
RANDOM_SEEDS = 20
SIGNAL_HORIZONS = [5, 10, 20]   # độ dài nắm giữ để đo chất lượng tín hiệu (chỉ để chẩn đoán)
GRID_RATIOS = [2, 3, 5, 8]      # lưới ngưỡng value_spike để kiểm tra kết luận không phụ thuộc ngưỡng
GRID_MOVES = [0.02, 0.04, 0.06]

RULES = {
    "A_value_spike": ("GTGD ≥ 3 lần TB20 và tăng ≥ 4%",
                      lambda s: s["value_spike"]),
    "B_spike_uptrend": ("Như A, chỉ khi VN-Index trên MA50",
                        lambda s: s["value_spike"] & (s["index_close_ma50"] > 0)),
    "C_new_high_no_limit": ("Vượt đỉnh 20 phiên, bỏ mã vừa tăng trần",
                            lambda s: s["new_high20"] & ~s["limit_up"]),
    "D_all_buy": ("Mọi ứng viên mua của bộ lọc",
                  lambda s: pd.Series(True, index=s.index)),
}


@dataclass
class Panel:
    """Giá dạng ma trận phiên × mã; NaN khi mã không có dòng ở phiên đó."""
    dates: pd.DatetimeIndex
    col: dict[str, int]
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    close_ffill: np.ndarray
    prev_close: np.ndarray


def load_panel(prices: dict[str, pd.DataFrame], calendar: pd.DatetimeIndex) -> Panel:
    symbols = sorted(prices)
    fields = {}
    for field in ["open", "high", "low", "close", "volume"]:
        wide = pd.DataFrame({s: prices[s].drop_duplicates("date").set_index("date")[field] for s in symbols})
        fields[field] = wide.reindex(calendar).reindex(columns=symbols)
    close_ffill = fields["close"].ffill()
    return Panel(dates=calendar, col={s: i for i, s in enumerate(symbols)},
                 **{k: v.to_numpy(dtype=float) for k, v in fields.items()},
                 close_ffill=close_ffill.to_numpy(dtype=float),
                 prev_close=close_ffill.shift(1).to_numpy(dtype=float))


def simulate_portfolio(panel: Panel, candidates: pd.DataFrame, capital: float, lot_size: int,
                       costs: dict, hold_days: int) -> tuple[pd.Series, pd.DataFrame, dict]:
    """Mô phỏng một vị thế theo danh sách ứng viên (date, symbol, score; score cao chọn trước).

    Trả về (equity tính bằng đồng theo phiên, danh sách lệnh, thống kê phụ).
    """
    buy_cost = costs["fee_per_side"]
    sell_cost = costs["fee_per_side"] + costs["sell_tax"]
    hold = max(hold_days, costs["min_hold_days"])
    n = len(panel.dates)

    cand = candidates[candidates["symbol"].isin(panel.col)]
    cand = cand.assign(i=panel.dates.get_indexer(cand["date"]), j=cand["symbol"].map(panel.col))
    cand = cand[cand["i"] >= 0].sort_values(["i", "score"], ascending=[True, False])
    by_day = cand.groupby("i")["j"].apply(list).to_dict()

    def tradable(i: int, j: int) -> bool:
        return not np.isnan(panel.open[i, j]) and panel.volume[i, j] > 0

    def ceiling_locked(i: int, j: int) -> bool:
        return panel.low[i, j] >= panel.prev_close[i, j] * (1 + LIMIT_HIT)

    def floor_locked(i: int, j: int) -> bool:
        return panel.high[i, j] <= panel.prev_close[i, j] * (1 - LIMIT_HIT)

    names = {j: s for s, j in panel.col.items()}
    cash, shares, held, entry_i = float(capital), 0, -1, -1
    equity = np.empty(n)
    trades: list[dict] = []
    blocked_top = 0

    def sell(i: int, price: float) -> None:
        nonlocal cash, shares
        proceeds = shares * price * PRICE_UNIT * (1 - sell_cost)
        cash += proceeds
        trades[-1].update(exit_date=panel.dates[i], exit_price=price, sessions=i - entry_i,
                          net_return=proceeds / trades[-1]["entry_value"] - 1)
        shares = 0

    for i in range(n):
        if shares and i - entry_i >= hold:
            if tradable(i, held) and not floor_locked(i, held):
                sell(i, panel.open[i, held])
            else:
                trades[-1]["stuck_sessions"] += 1

        if not shares and i > 0:
            for rank, j in enumerate(by_day.get(i - 1, [])):
                if not tradable(i, j) or ceiling_locked(i, j):
                    blocked_top += rank == 0
                    continue
                price = panel.open[i, j]
                per_lot = price * PRICE_UNIT * lot_size * (1 + buy_cost)
                lots = int(cash // per_lot)
                if lots < 1:
                    continue
                cost = lots * per_lot
                trades.append({"symbol": names[j], "signal_date": panel.dates[i - 1],
                               "entry_date": panel.dates[i], "entry_price": price,
                               "entry_gap": price / panel.close[i - 1, j] - 1,
                               "entry_value": cost, "invested": cost / cash, "stuck_sessions": 0})
                cash -= cost
                shares, held, entry_i = lots * lot_size, j, i
                break
        equity[i] = cash + (shares * panel.close_ffill[i, held] * PRICE_UNIT if shares else 0.0)

    if shares:
        sell(n - 1, panel.close_ffill[n - 1, held])
        equity[-1] = cash

    cols = ["symbol", "signal_date", "entry_date", "entry_price", "entry_gap", "exit_date", "exit_price",
            "sessions", "stuck_sessions", "net_return", "entry_value", "invested"]
    trade_df = pd.DataFrame(trades).reindex(columns=cols)
    held_days = sum(t.get("sessions", 0) or 0 for t in trades)
    stats = {
        "blocked_top": int(blocked_top),
        "chase_rate": float((trade_df["entry_gap"] > CHASE_GAP).mean()) if len(trade_df) else 0.0,
        "avg_entry_gap": float(trade_df["entry_gap"].mean()) if len(trade_df) else 0.0,
        "stuck_trades": int((trade_df["stuck_sessions"] > 0).sum()),
        "stuck_sessions": int(trade_df["stuck_sessions"].sum()),
        "exposure": held_days / n if n else 0.0,
        "avg_invested": float(trade_df["invested"].mean()) if len(trade_df) else 0.0,
    }
    return pd.Series(equity, index=panel.dates, name="equity"), trade_df, stats


def forward_returns(panel: Panel, rows: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Lợi nhuận gộp (chưa phí) sau mỗi tín hiệu, không phụ thuộc vốn hay lệnh trước.

    open_to_open: mua mở cửa t+1, bán mở cửa t+1+horizon (cách mô phỏng làm).
    close_to_close: đóng cửa t → đóng cửa t+horizon (chỉ đạt được nếu mua ngay phiên ATC ngày t).
    Kết quả giữ nguyên index của `rows`; NaN khi chưa đủ phiên hoặc mã không có trong panel.
    """
    i = panel.dates.get_indexer(rows["date"])
    j = rows["symbol"].map(panel.col).to_numpy(dtype=float)
    ok = (i >= 0) & ~np.isnan(j) & (i + 1 + horizon < len(panel.dates))
    oo = np.full(len(rows), np.nan)
    cc = np.full(len(rows), np.nan)
    ii, jj = i[ok], j[ok].astype(int)
    oo[ok] = panel.open[ii + 1 + horizon, jj] / panel.open[ii + 1, jj] - 1
    cc[ok] = panel.close_ffill[ii + horizon, jj] / panel.close[ii, jj] - 1
    return pd.DataFrame({"open_to_open": oo, "close_to_close": cc}, index=rows.index)


def summarize_returns(r: pd.DataFrame, round_trip: float) -> dict:
    oo, cc = r["open_to_open"].dropna(), r["close_to_close"].dropna()
    return {"n": int(len(oo)), "open_to_open_mean": float(oo.mean()), "open_to_open_median": float(oo.median()),
            "open_to_open_hit": float((oo > 0).mean()), "open_to_open_net_mean": float(oo.mean() - round_trip),
            "close_to_close_mean": float(cc.mean()), "close_to_close_median": float(cc.median())}


def drop_top_return(trades: pd.DataFrame, k: int = 2) -> float:
    """Lợi nhuận gộp của các lệnh sau khi bỏ k lệnh lãi lớn nhất (tiêu chí 4 ở mục 7 PLAN)."""
    r = trades["net_return"].dropna().sort_values()
    return float(np.prod(1 + r.iloc[:-k]) - 1) if len(r) > k else float("nan")


def yearly_returns(equity: pd.Series) -> dict[str, float]:
    last = equity.groupby(equity.index.year).last()
    first = equity.iloc[0]
    prev = pd.concat([pd.Series([first], index=[last.index[0] - 1]), last]).shift(1).iloc[1:]
    return {str(y): float(last[y] / prev[y] - 1) for y in last.index}


def evaluate(panel: Panel, candidates: pd.DataFrame, settings: dict, costs: dict | None = None,
             hold: int | None = None) -> dict:
    cap = settings["capital"]
    costs = costs or settings["costs"]
    equity, trades, stats = simulate_portfolio(panel, candidates, cap["amount"], cap["lot_size"], costs,
                                               hold or settings["target"]["horizon_days"])
    m = metrics(equity / cap["amount"], trades.dropna(subset=["net_return"]))
    return {**m, **stats, "drop_top2_return": drop_top_return(trades), "yearly": yearly_returns(equity)}


def _double(costs: dict) -> dict:
    return {**costs, "fee_per_side": costs["fee_per_side"] * 2, "sell_tax": costs["sell_tax"] * 2}


def run_all(features: pd.DataFrame, prices: dict[str, pd.DataFrame], index_df: pd.DataFrame,
            settings: dict, seeds: int = RANDOM_SEEDS) -> dict:
    start, end = features["date"].min(), features["date"].max()
    calendar = pd.DatetimeIndex(index_df["date"])
    calendar = calendar[(calendar >= start) & (calendar <= end)]
    panel = load_panel(prices, calendar)
    scanned = scan_frame(features, settings)
    buy = scanned[scanned["group"] == "buy"]

    rules = {}
    for name, (desc, select) in RULES.items():
        rows = buy[select(buy)]
        cand = rows[["date", "symbol"]].assign(score=rows["value_ratio20"])
        rules[name] = {"description": desc, "signal_days": int(rows["date"].nunique()),
                       "base": evaluate(panel, cand, settings),
                       "double_costs": evaluate(panel, cand, settings, _double(settings["costs"]))}

    safe = features[is_safe(safety_checks(features, settings))]
    random_runs = []
    for seed in range(seeds):
        rng = np.random.default_rng(seed)
        cand = safe[["date", "symbol"]].assign(score=rng.random(len(safe)))
        random_runs.append(evaluate(panel, cand, settings))
    keys = ["total_return", "cagr", "max_drawdown", "sharpe", "win_rate", "n_trades"]
    random_summary = {k: {"p10": float(np.percentile([r[k] for r in random_runs], 10)),
                          "median": float(np.median([r[k] for r in random_runs])),
                          "p90": float(np.percentile([r[k] for r in random_runs], 90))} for k in keys}
    for res in rules.values():
        res["beats_random_share"] = float(np.mean([res["base"]["total_return"] > r["total_return"]
                                                   for r in random_runs]))

    costs = settings["costs"]
    round_trip = 2 * costs["fee_per_side"] + costs["sell_tax"]
    signal_quality = {}
    for h in SIGNAL_HORIZONS:
        by_set = {"safe_all": summarize_returns(forward_returns(panel, safe, h), round_trip)}
        for name, (_, select) in RULES.items():
            rows = buy[select(buy)].sort_values(["date", "value_ratio20"], ascending=[True, False])
            by_set[f"{name}_top1"] = summarize_returns(
                forward_returns(panel, rows.groupby("date").head(1), h), round_trip)
        signal_quality[str(h)] = by_set

    horizon = settings["target"]["horizon_days"]
    grid = []
    for ratio in GRID_RATIOS:
        for move in GRID_MOVES:
            rows = safe[(safe["value_ratio20"] >= ratio) & (safe["ret_1"] >= move)]
            q = summarize_returns(forward_returns(panel, rows, horizon), round_trip)
            grid.append({"value_ratio": ratio, "price_move": move, **q})

    idx =index_df.set_index("date")["close"].reindex(calendar).ffill()
    vnindex = metrics(idx / idx.iloc[0], pd.DataFrame(columns=["net_return"]))
    vnindex["yearly"] = yearly_returns(idx)
    for res in rules.values():
        res["beats_vnindex"] = bool(res["base"]["total_return"] > vnindex["total_return"])
        res["beats_vnindex_double_costs"] = bool(res["double_costs"]["total_return"] > vnindex["total_return"])
    return {"period": [f"{calendar[0]:%Y-%m-%d}", f"{calendar[-1]:%Y-%m-%d}"], "rules": rules,
            "signal_quality": signal_quality, "threshold_grid": grid,
            "random": {"seeds": seeds, "summary": random_summary,
                       "safe_rows_per_day": float(safe.groupby("date").size().median())},
            "vnindex_buy_hold": vnindex}


def _print(report: dict) -> None:
    print(f"\nGiai đoạn {report['period'][0]} → {report['period'][1]}, vốn "
          f"{report['settings']['capital']['amount'] / 1e6:g} triệu, giữ {report['settings']['hold_days']} phiên")
    head = (f"{'':<22}{'Tổng':>9}{'CAGR':>8}{'MaxDD':>8}{'Sharpe':>8}{'Thắng':>7}{'Lệnh':>6}"
            f"{'Phí x2':>9}{'Bỏ top2':>9}{'Đuổi':>6}{'Kẹt':>5}{'>NN':>6}")
    print(head)
    for name, r in report["rules"].items():
        b = r["base"]
        print(f"{name:<22}{b['total_return']:>9.1%}{b['cagr']:>8.1%}{b['max_drawdown']:>8.1%}"
              f"{b['sharpe']:>8.2f}{b['win_rate']:>7.0%}{b['n_trades']:>6}"
              f"{r['double_costs']['total_return']:>9.1%}{b['drop_top2_return']:>9.1%}"
              f"{b['chase_rate']:>6.0%}{b['stuck_trades']:>5}{r['beats_random_share']:>6.0%}")
    rs = report["random"]["summary"]
    print(f"{'Ngẫu nhiên (trung vị)':<22}{rs['total_return']['median']:>9.1%}{rs['cagr']['median']:>8.1%}"
          f"{rs['max_drawdown']['median']:>8.1%}{rs['sharpe']['median']:>8.2f}"
          f"{rs['win_rate']['median']:>7.0%}{rs['n_trades']['median']:>6.0f}")
    print(f"{'  khoảng p10–p90':<22}{rs['total_return']['p10']:>9.1%} → {rs['total_return']['p90']:.1%}")
    v = report["vnindex_buy_hold"]
    print(f"{'VN-Index mua và giữ':<22}{v['total_return']:>9.1%}{v['cagr']:>8.1%}{v['max_drawdown']:>8.1%}"
          f"{v['sharpe']:>8.2f}")
    print("\nĐuổi: tỉ lệ lệnh mở cửa cao hơn đóng cửa ngày tín hiệu trên 3%. Kẹt: số lệnh phải dời ngày bán."
          "\n>NN: tỉ lệ lần chạy ngẫu nhiên mà quy tắc thắng (theo tổng lợi nhuận).")

    print("\nChất lượng tín hiệu (mỗi tín hiệu tính riêng, chưa phí; 'sau phí' trừ một vòng mua bán):")
    print(f"{'':<26}{'phiên':>6}{'n':>7}{'mở→mở TB':>10}{'trung vị':>10}{'>0':>6}{'sau phí':>9}{'đóng→đóng TB':>14}")
    for h, by_set in report["signal_quality"].items():
        for name, q in by_set.items():
            print(f"{name:<26}{h:>6}{q['n']:>7}{q['open_to_open_mean']:>10.2%}{q['open_to_open_median']:>10.2%}"
                  f"{q['open_to_open_hit']:>6.0%}{q['open_to_open_net_mean']:>9.2%}{q['close_to_close_mean']:>14.2%}")

    print(f"\nLưới ngưỡng đột biến (mọi mã an toàn có đột biến, {report['settings']['hold_days']} phiên, chưa phí):")
    print(f"{'GTGD ≥':>7}{'tăng ≥':>8}{'n':>7}{'mở→mở TB':>10}{'trung vị':>10}{'đóng→đóng TB':>14}")
    for g in report["threshold_grid"]:
        print(f"{g['value_ratio']:>7}{g['price_move']:>8.0%}{g['n']:>7}{g['open_to_open_mean']:>10.2%}"
              f"{g['open_to_open_median']:>10.2%}{g['close_to_close_mean']:>14.2%}")


def main() -> None:
    s = get_settings()
    raw = get_path("raw")
    features = pd.read_parquet(get_path("processed") / "features.parquet")
    symbols = sorted(features["symbol"].unique())
    prices = {sym: pd.read_parquet(raw / f"{sym}.parquet") for sym in symbols}
    index_df = pd.read_parquet(raw / f"{s['market']['index']}.parquet")

    report = run_all(features, prices, index_df, s)
    report = {
        "generated_at": pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds"),
        **report,
        "settings": {"capital": s["capital"], "hold_days": s["target"]["horizon_days"], "costs": s["costs"],
                     "screener": s["screener"], "universe": {k: v for k, v in s["universe"].items()
                                                              if k.startswith("min_")}},
        "caveats": [
            "Sai lệch sống sót: chỉ gồm mã đang niêm yết HOSE tại ngày chụp danh sách.",
            "Giá quá khứ đã điều chỉnh cổ tức: điều kiện vừa vốn và số lô là gần đúng.",
            "Không lọc trạng thái cảnh báo/kiểm soát trong quá khứ (không có lịch sử).",
            "Mã từng giao dịch ở UPCoM/HNX có biên độ khác ±7% ở giai đoạn đó.",
        ],
    }
    _print(report)
    out = get_path("reports") / "screener_backtest.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    log.info("Đã ghi %s", out)


if __name__ == "__main__":
    main()
