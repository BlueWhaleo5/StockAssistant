"""P3: đo sai lệch sống sót của model_10 bằng cách đưa các mã đã rời HOSE vào nghiên cứu.

Ba biến thể, cùng quy trình (đặc trưng → yếu tố → walk-forward model_10 → danh mục):
- base:   như hiện tại, chỉ các mã đang ở HOSE (kể cả giai đoạn trước khi chúng lên HOSE);
- former: thêm các mã đã rời HOSE (src.data.former), chỉ được chọn trong thời gian còn ở HOSE;
- full:   như former, và các mã hiện tại cũng chỉ được chọn trong thời gian đã ở HOSE (bỏ giai đoạn ở HNX/UPCoM
          trước khi chuyển sàn: đưa chúng vào là "biết trước" mã nào sẽ lên HOSE).

Sau khi rời HOSE, mã vẫn có giá (giao dịch ở UPCoM) để bán ra; mã ngừng giao dịch hẳn thì kẹt. Kịch bản xấu nhất
"kẹt = mất trắng": giá trị vị thế kẹt về 0 ở phiên kế tiếp sau phiên giao dịch cuối cùng + STUCK_AFTER phiên.

Chỉ dùng dữ liệu đến CUTOFF (trước giai đoạn tiền ảo) để không làm bẩn giai đoạn kiểm chứng ngoài mẫu.
Đầu ra: reports/research/survivorship.json. Không ghi đè research.parquet / research_model.parquet.

Chạy: python -m src.research.survivorship   (cần trước: python -m src.data.former fetch && ... classify)
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

from src.backtest.screener import forward_returns, load_panel
from src.config import get_path, get_settings
from src.data.former import former_dir, hose_periods, membership_file
from src.features.build import FEATURES, build_features
from src.research import tracking
from src.research.analysis import daily_rank_ic, ic_summary, quantile_excess
from src.research.factors import FACTOR_NAMES, compute_factors
from src.research.model import rank_label, walk_forward_rank
from src.research.portfolio import simulate_topk
from src.research.run import IS_END, _metrics, _write
from src.utils.logging import get_logger

log = get_logger(__name__)
CUTOFF = pd.Timestamp("2026-10-30")      # phiên cuối trước tiền ảo (bắt đầu 02/11/2026)
H = 10
SEEDS = [1, 2, 3]
STUCK_AFTER = 20                          # ngừng giao dịch quá 20 phiên trước CUTOFF: coi là kẹt hẳn
CONFIGS = {                               # (vốn, k, R, đệm, lớp rủi ro, lô lẻ)
    "tiền ảo: 10tr, k5 R10, VN30>MA200, lô chẵn": (10e6, 5, 10, 2, "vn30", False),
    "không lớp rủi ro: 10tr, k5 R10, lô chẵn": (10e6, 5, 10, 2, None, False),
    "nghiên cứu: 2tr, k5 R10, VN30>MA200, lô lẻ": (2e6, 5, 10, 2, "vn30", True),
}


def _cut(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["date"] <= CUTOFF].reset_index(drop=True)


def load_prices(s: dict) -> tuple[dict, dict, pd.DataFrame, pd.DataFrame]:
    """(giá mã hiện tại, giá mã đã rời HOSE, khoảng thời gian ở HOSE của mọi mã, VN-Index)."""
    raw = get_path("raw")
    feats = pd.read_parquet(get_path("processed") / "features.parquet", columns=["symbol"])
    current = {sym: _cut(pd.read_parquet(raw / f"{sym}.parquet")) for sym in sorted(feats["symbol"].unique())}
    members = pd.read_parquet(membership_file())
    former = {}
    for sym in sorted(set(members["symbol"]) - set(current)):
        df = _cut(pd.read_parquet(former_dir() / f"{sym}.parquet"))
        if len(df):
            former[sym] = df
    cur_periods = pd.DataFrame([{"symbol": sym, "start": a, "end": b}
                                for sym, df in current.items() for a, b in hose_periods(df)])
    periods = pd.concat([cur_periods, members[members["symbol"].isin(former)]], ignore_index=True)
    index_df = _cut(pd.read_parquet(raw / f"{s['market']['index']}.parquet"))
    log.info("Mã hiện tại %d, mã đã rời HOSE %d", len(current), len(former))
    return current, former, periods, index_df


def in_periods(rows: pd.DataFrame, periods: pd.DataFrame) -> np.ndarray:
    """Dòng (date, symbol) nằm trong một khoảng ở HOSE của mã đó."""
    out = np.zeros(len(rows), dtype=bool)
    dates = rows["date"].to_numpy()
    for sym, idx in rows.groupby("symbol").indices.items():
        for p in periods[periods["symbol"] == sym].itertuples():
            out[idx] |= (dates[idx] >= np.datetime64(p.start)) & (dates[idx] <= np.datetime64(p.end))
    return out


def dataset(prices: dict, index_df: pd.DataFrame, s: dict, eligible=None) -> tuple[pd.DataFrame, object]:
    """Như research.run.build_dataset, cộng điều kiện `eligible(rows) -> mảng bool` (đang ở HOSE)."""
    calendar = pd.DatetimeIndex(index_df["date"])
    f = build_features(prices, index_df, s["target"]["horizon_days"], s["target"]["threshold"])
    uni = s["universe"]
    keep = (f["avg_value20"] >= uni["min_avg_value_20d"]) & (f["listed_sessions"] >= uni["min_listed_sessions"])
    if eligible is not None:
        keep &= eligible(f)
    data = f.loc[keep, ["date", "symbol", "close", *FEATURES]]
    data = data.merge(compute_factors(prices, calendar), on=["date", "symbol"], how="left").reset_index(drop=True)
    panel = load_panel(prices, calendar[calendar >= f["date"].min()])
    data[f"fwd_ret_{H}"] = forward_returns(panel, data, H)["open_to_open"]
    return data, f


def stuck_prices(prices: dict, calendar: pd.DatetimeIndex) -> dict:
    """Kịch bản xấu nhất: mã ngừng giao dịch hẳn trước CUTOFF thì có một phiên giá ~0 (không bán được, chỉ định giá)."""
    out = {}
    for sym, df in prices.items():
        last = df["date"].max()
        after = calendar[calendar > last]
        if len(after) > STUCK_AFTER:
            ghost = pd.DataFrame({"date": [after[STUCK_AFTER]], "open": [np.nan], "high": [np.nan], "low": [np.nan],
                                  "close": [1e-6], "volume": [0]})
            df = pd.concat([df, ghost], ignore_index=True)
        out[sym] = df
    return out


def evaluate(data: pd.DataFrame, score: pd.Series, prices: dict, calendar: pd.DatetimeIndex, overlay: pd.Series,
             s: dict) -> dict:
    oos = data[data["date"] >= IS_END].assign(score=score)
    ic = daily_rank_ic(oos.dropna(subset=["score"]), "score", f"fwd_ret_{H}")
    q = quantile_excess(oos.dropna(subset=["score", f"fwd_ret_{H}"]), "score", f"fwd_ret_{H}")
    res = {"ic": ic_summary(ic, H), "quintile_excess": {str(k): float(v) for k, v in q.mean().items()},
           "rows_oos": int(len(oos)), "symbols_oos": int(oos["symbol"].nunique())}
    cal = calendar[calendar >= IS_END]
    sc = oos[["date", "symbol", "score"]].dropna()
    for scenario, px in [("thoát được ở UPCoM", prices), ("kẹt = mất trắng", stuck_prices(prices, calendar))]:
        panel = load_panel(px, cal)
        for name, (cap, k, r, b, o, odd) in CONFIGS.items():
            eq, trades, st = simulate_topk(panel, sc, cap, s["costs"], k, r, b, odd_lot=odd,
                                           odd_slippage=0.002 if odd else 0.0,
                                           overlay=overlay if o else None)
            m = _metrics(eq, cap, trades)
            res.setdefault("portfolios", {}).setdefault(name, {})[scenario] = {
                "total_return": m["total_return"], "cagr": m["cagr"], "max_drawdown": m["max_drawdown"],
                "sharpe": m["sharpe"], "yearly": m["yearly"], "trades": int(len(trades)),
                "worst_trades": trades.nsmallest(3, "net_return").assign(
                    entry_date=lambda t: t["entry_date"].dt.strftime("%Y-%m-%d"),
                    exit_date=lambda t: t["exit_date"].dt.strftime("%Y-%m-%d")).to_dict("records"),
                **{k2: st[k2] for k2 in ["avg_positions", "stuck_sell_days"]}}
    return res


def variants(s: dict) -> tuple[dict, pd.DataFrame, pd.Series]:
    """{tên biến thể: (giá, điều kiện đang ở HOSE)}, VN-Index, lớp rủi ro VN30>MA200 (đều cắt ở CUTOFF)."""
    current, former, periods, index_df = load_prices(s)
    vn30 = _cut(pd.read_parquet(get_path("raw") / f"{s['timing']['target']}.parquet")).set_index("date")["close"]
    both = {**current, **former}
    former_set = set(former)
    out = {
        "base": (current, None),
        "former": (both, lambda f: ~f["symbol"].isin(former_set).to_numpy() | in_periods(f, periods)),
        "full": (both, lambda f: in_periods(f, periods)),
    }
    return out, index_df, vn30 > vn30.rolling(200).mean()


def load_variant(name: str, s: dict, cache: bool = True) -> tuple[pd.DataFrame, dict, pd.DataFrame, pd.Series]:
    """(dữ liệu nghiên cứu, giá, VN-Index, lớp rủi ro) của một biến thể. Dữ liệu được lưu lại ở
    data/processed/research_<tên>.parquet để lần sau không phải dựng lại (xoá file để dựng lại)."""
    vs, index_df, overlay = variants(s)
    prices, elig = vs[name]
    path = get_path("processed") / f"research_{name}.parquet"
    if cache and path.exists():
        data = pd.read_parquet(path)
    else:
        data, _ = dataset(prices, index_df, s, elig)
        data.to_parquet(path, index=False)
    return data, prices, index_df, overlay


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    s = get_settings()
    t0 = time.monotonic()
    variants_, index_df, overlay = variants(s)
    calendar = pd.DatetimeIndex(index_df["date"])
    former_set = {sym for sym in variants_["full"][0] if sym not in variants_["base"][0]}
    periods_count = len(former_set)
    report = {"cutoff": f"{CUTOFF:%Y-%m-%d}", "former_symbols": periods_count, "variants": {}}
    base_keys = None
    for name, (px, elig) in variants_.items():
        log.info("P3 %s: dựng dữ liệu (%d mã)", name, len(px))
        data, _ = dataset(px, index_df, s, elig)
        keys = set(zip(data["date"], data["symbol"]))
        if base_keys is None:
            base_keys = keys
        added = data[[k not in base_keys for k in zip(data["date"], data["symbol"])]]
        log.info("P3 %s: %d dòng, %d mã; train model_10 walk-forward", name, len(data), data["symbol"].nunique())
        data["rank_label_10"] = rank_label(data, f"fwd_ret_{H}")
        score, _ = walk_forward_rank(data, FEATURES + FACTOR_NAMES, "rank_label_10", s["validation"], gap=H + 1,
                                     seeds=SEEDS)
        res = evaluate(data, score, px, calendar, overlay, s)
        res.update({"rows": int(len(data)), "symbols": int(data["symbol"].nunique()),
                    "rows_added_vs_base": int(len(added)), "rows_removed_vs_base": int(len(base_keys - keys)),
                    "added_fwd_ret_mean": float(added[f"fwd_ret_{H}"].mean()) if len(added) else None,
                    "all_fwd_ret_mean": float(data[f"fwd_ret_{H}"].mean())})
        report["variants"][name] = res
        log.info("P3 %s xong (%.0f giây): IC %.3f", name, time.monotonic() - t0, res["ic"]["ic_mean"])
    _write("survivorship.json", report)
    tracking.log_report("p3_survivorship", report, params={"cutoff": f"{CUTOFF:%Y-%m-%d}", "seeds": SEEDS})
    _print(report)


def _print(report: dict) -> None:
    print(f"\nP3 – sai lệch sống sót, dữ liệu đến {report['cutoff']}, thêm {report['former_symbols']} mã đã rời HOSE")
    for name, v in report["variants"].items():
        ic = v["ic"]
        print(f"\n[{name}] {v['symbols']} mã, {v['rows']} dòng (thêm {v['rows_added_vs_base']}, bớt "
              f"{v['rows_removed_vs_base']} so với base); lợi nhuận {H} phiên TB: dòng thêm "
              f"{(v['added_fwd_ret_mean'] or float('nan')):+.2%}, mọi dòng {v['all_fwd_ret_mean']:+.2%}")
        print(f"  RankIC ngoài mẫu {ic['ic_mean']:.3f} (t {ic['t_stat']:.1f}, IC>0 {ic['ic_pos']:.0%}); "
              "nhóm 1→5: " + " ".join(f"{x:+.2%}" for x in v["quintile_excess"].values()))
        for cfg, sc in v["portfolios"].items():
            print(f"  {cfg}: " + "; ".join(f"{k} {r['total_return']:+.1%} (MaxDD {r['max_drawdown']:.0%})"
                                          for k, r in sc.items()))


if __name__ == "__main__":
    main()
