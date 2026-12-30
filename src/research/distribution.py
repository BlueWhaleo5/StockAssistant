"""Phân phối kết quả qua nhiều lần train: một con số backtest không đủ để so sánh cấu hình.

P3 cho thấy cùng RankIC mà tổng lợi nhuận danh mục 5 mã dao động +142% đến +202% chỉ vì mô hình được train lại.
Công cụ này train walk-forward K nhóm seed (mỗi nhóm SEEDS_PER_GROUP seed như tiền ảo), rồi chạy mọi cấu hình
danh mục trên cùng các nhóm đó và báo:
- phân phối (trung vị, p10, p90) của tổng lợi nhuận, MaxDD, RankIC qua các nhóm;
- so sánh theo cặp với cấu hình tham chiếu: trên cùng một nhóm seed (cùng mô hình), cấu hình nào hơn bao nhiêu
  lần trong K. Ghép cặp loại phần nhiễu chung do mô hình, nên nhạy hơn nhiều so với so hai con số rời;
- danh mục điểm ngẫu nhiên cùng cấu hình làm mốc.

Dùng chung cho P1/P2: score_groups() với hai bộ đầu vào khác nhau nhưng cùng nhóm seed rồi paired() để so.

python -m src.research.distribution [--variant full] [--groups 10]
Đầu ra: reports/research/distribution_<biến thể>.json; điểm từng nhóm lưu data/processed/dist_scores_<...>.parquet
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import time

import numpy as np
import pandas as pd

from src.backtest.screener import load_panel
from src.config import get_path, get_settings
from src.features.build import FEATURES
from src.research import tracking
from src.research.analysis import daily_rank_ic, ic_summary
from src.research.factors import FACTOR_NAMES
from src.research.model import rank_label, walk_forward_rank
from src.research.portfolio import simulate_topk
from src.research.run import IS_END, _metrics, _write
from src.research.survivorship import load_variant
from src.utils.logging import get_logger

log = get_logger(__name__)
H = 10
SEEDS_PER_GROUP = 3
SEED_BASE = 1000                     # nhóm g dùng seed SEED_BASE + 3g .. +3g+2 (khác seed 1–3 đã dùng để chọn cấu hình)
RANDOM_SCORES = 20
CAPITAL = 10e6
REFERENCE = "k5 R10 VN30"            # cấu hình đang chạy tiền ảo
CONFIGS = {                          # tên: (k, R, đệm, lớp rủi ro VN30>MA200?) — vốn 10 triệu, chỉ lô chẵn như tiền ảo
    "k5 R10 VN30": (5, 10, 2, True),
    "k5 R5 VN30": (5, 5, 2, True),
    "k5 R20 VN30": (5, 20, 2, True),
    "k10 R10 VN30": (10, 10, 2, True),
    "k5 R10 không lớp rủi ro": (5, 10, 2, False),
}


def group_seeds(g: int) -> list[int]:
    return [SEED_BASE + SEEDS_PER_GROUP * g + i for i in range(SEEDS_PER_GROUP)]


def score_groups(data: pd.DataFrame, cols: list[str], groups: int, s: dict, cache=None) -> pd.DataFrame:
    """Điểm ngoài mẫu của từng nhóm seed: cột g0..g{K-1}, cùng index với data. cache: đường dẫn parquet để
    dùng lại các nhóm đã train (chỉ train thêm nhóm còn thiếu)."""
    label = f"rank_label_{H}"
    if label not in data:
        data[label] = rank_label(data, f"fwd_ret_{H}")
    out = pd.DataFrame(index=data.index)
    fingerprint = hashlib.sha256(pd.util.hash_pandas_object(data[["date", "symbol", label, *cols]]).values.tobytes())
    fingerprint.update(str((cols, s["validation"], H, SEED_BASE, SEEDS_PER_GROUP)).encode())
    if cache is not None and cache.exists():
        old = pd.read_parquet(cache)
        if len(old) == len(data) and old.attrs.get("fingerprint") == fingerprint.hexdigest():
            out = old.set_index(data.index)
    for g in range(groups):
        if f"g{g}" in out:
            continue
        t0 = time.monotonic()
        score, _ = walk_forward_rank(data, cols, label, s["validation"], gap=H + 1, seeds=group_seeds(g))
        out[f"g{g}"] = score
        log.info("Nhóm seed %d/%d xong (%.0f giây)", g + 1, groups, time.monotonic() - t0)
        if cache is not None:
            out.attrs["fingerprint"] = fingerprint.hexdigest()
            out.reset_index(drop=True).to_parquet(cache, index=False)
    return out[[f"g{g}" for g in range(groups)]]


def simulate_all(data: pd.DataFrame, scores: pd.DataFrame, prices: dict, calendar: pd.DatetimeIndex,
                 overlay: pd.Series, s: dict, configs: dict = CONFIGS) -> pd.DataFrame:
    """Một dòng cho mỗi (nhóm, cấu hình): tổng lợi nhuận, MaxDD, Sharpe, RankIC của nhóm."""
    oos = data["date"] >= IS_END
    panel = load_panel(prices, calendar[calendar >= IS_END])
    rows = []
    for g in scores.columns:
        d = data.loc[oos, ["date", "symbol", f"fwd_ret_{H}"]].assign(score=scores.loc[oos, g]).dropna(subset=["score"])
        ic = ic_summary(daily_rank_ic(d, "score", f"fwd_ret_{H}"), H)
        for name, (k, r, b, use_overlay, *extra) in configs.items():
            eq, trades, st = simulate_topk(panel, d[["date", "symbol", "score"]], CAPITAL, s["costs"], k, r, b,
                                           odd_lot=False, odd_slippage=0.0, overlay=overlay if use_overlay else None,
                                           **(extra[0] if extra else {}))
            m = _metrics(eq, CAPITAL, trades)
            rows.append({"group": g, "config": name, "total_return": m["total_return"],
                         "max_drawdown": m["max_drawdown"], "sharpe": m["sharpe"], "ic": ic["ic_mean"],
                         "ic_t": ic["t_stat"], "trades": int(len(trades)),
                         "trade_mean": float(trades["net_return"].mean()) if len(trades) else float("nan"),
                         "trade_win": float((trades["net_return"] > 0).mean()) if len(trades) else float("nan"),
                         "turnover": st["turnover_per_year"]})
    return pd.DataFrame(rows)


def top_tail(data: pd.DataFrame, scores: pd.DataFrame, top: float = 0.2) -> pd.DataFrame:
    """Chất lượng đuôi trên (bài học P1): lợi nhuận vượt trung bình ngày của nhóm `top` điểm cao nhất, mỗi H phiên,
    ngoài mẫu. Một dòng mỗi (nhóm seed, năm) và năm = 'all' cho toàn giai đoạn."""
    oos = data["date"] >= IS_END
    rows = []
    for g in scores.columns:
        d = data.loc[oos, ["date", f"fwd_ret_{H}"]].assign(score=scores.loc[oos, g]).dropna()
        d["ex"] = d[f"fwd_ret_{H}"] - d.groupby("date")[f"fwd_ret_{H}"].transform("mean")
        sel = d[d.groupby("date")["score"].rank(pct=True) > 1 - top]
        daily = sel.groupby("date")["ex"].mean()
        rows.append({"group": g, "year": "all", "top_excess": float(daily.mean())})
        rows += [{"group": g, "year": str(y), "top_excess": float(v)} for y, v in daily.groupby(daily.index.year).mean().items()]
    return pd.DataFrame(rows)


def random_baseline(data: pd.DataFrame, prices: dict, calendar: pd.DatetimeIndex, overlay: pd.Series, s: dict,
                    n: int = RANDOM_SCORES, configs: dict = CONFIGS) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    scores = pd.DataFrame({f"r{i}": rng.random(len(data)) for i in range(n)}, index=data.index)
    return simulate_all(data, scores, prices, calendar, overlay, s, configs)


def summarize(res: pd.DataFrame, rand: pd.DataFrame | None = None) -> dict:
    out = {}
    for name, g in res.groupby("config", sort=False):
        t = g["total_return"]
        out[name] = {"groups": int(len(g)), "median": float(t.median()), "p10": float(t.quantile(0.1)),
                     "p90": float(t.quantile(0.9)), "min": float(t.min()), "max": float(t.max()),
                     "maxdd_median": float(g["max_drawdown"].median()), "sharpe_median": float(g["sharpe"].median())}
        if rand is not None:
            r = rand.loc[rand["config"] == name, "total_return"]
            out[name].update({"random_median": float(r.median()), "random_p90": float(r.quantile(0.9)),
                              "share_groups_above_random_p90": float((t > r.quantile(0.9)).mean())})
    return out


def paired(res: pd.DataFrame, a: str, b: str, col: str = "config", value: str = "total_return") -> dict:
    """So a với b trên cùng nhóm seed theo cột `value`: chênh lệch trung vị và số nhóm a lớn hơn b."""
    wide = res.pivot_table(index="group", columns=col, values=value)
    diff = (wide[a] - wide[b]).dropna()
    wins = int((diff > 0).sum())
    return {"a": a, "b": b, "groups": int(len(diff)), "median_diff": float(diff.median()),
            "p10_diff": float(diff.quantile(0.1)), "p90_diff": float(diff.quantile(0.9)), "a_wins": wins,
            "sign_test_p": sign_test(wins, len(diff))}


def sign_test(wins: int, n: int) -> float:
    """p-value hai phía của kiểm định dấu (a và b ngang nhau thì mỗi nhóm thắng với xác suất 1/2)."""
    if n == 0:
        return float("nan")
    from math import comb
    k = min(wins, n - wins)
    return float(min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Phân phối kết quả model_10 qua nhiều nhóm seed")
    parser.add_argument("--variant", default="full", choices=["base", "former", "full"])
    parser.add_argument("--groups", type=int, default=10)
    args = parser.parse_args()
    s = get_settings()
    data, prices, index_df, overlay = load_variant(args.variant, s)
    calendar = pd.DatetimeIndex(index_df["date"])
    cache = get_path("processed") / f"dist_scores_{args.variant}.parquet"
    scores = score_groups(data, FEATURES + FACTOR_NAMES, args.groups, s, cache)
    res = simulate_all(data, scores, prices, calendar, overlay, s)
    rand = random_baseline(data, prices, calendar, overlay, s)
    report = {"variant": args.variant, "groups": args.groups, "seeds_per_group": SEEDS_PER_GROUP,
              "capital": CAPITAL, "configs": {k: list(v) for k, v in CONFIGS.items()},
              "ic": {"median": float(res.groupby("group")["ic"].first().median()),
                     "min": float(res["ic"].min()), "max": float(res["ic"].max())},
              "summary": summarize(res, rand),
              "paired_vs_reference": {c: paired(res, c, REFERENCE) for c in CONFIGS if c != REFERENCE},
              "rows": res.to_dict("records")}
    _write(f"distribution_{args.variant}.json", report)
    tracking.log_report("seed_distribution", {k: v for k, v in report.items() if k != "rows"}, name=f"{args.variant}-{args.groups}-nhom",
                        params={"variant": args.variant, "groups": args.groups, "seeds_per_group": SEEDS_PER_GROUP, "capital": CAPITAL})
    _print(report)


def _print(r: dict) -> None:
    print(f"\nPhân phối qua {r['groups']} nhóm seed (mỗi nhóm {r['seeds_per_group']} seed), tập {r['variant']}, "
          f"vốn {r['capital'] / 1e6:.0f} triệu lô chẵn, ngoài mẫu từ {IS_END:%Y-%m-%d}")
    print(f"RankIC: trung vị {r['ic']['median']:.3f}, từ {r['ic']['min']:.3f} đến {r['ic']['max']:.3f}")
    print(f"{'cấu hình':<26}{'trung vị':>9}{'p10':>8}{'p90':>8}{'min':>8}{'max':>8}{'MaxDD':>7}{'NN p50':>8}{'NN p90':>8}")
    for name, v in r["summary"].items():
        print(f"{name:<26}{v['median']:>9.0%}{v['p10']:>8.0%}{v['p90']:>8.0%}{v['min']:>8.0%}{v['max']:>8.0%}"
              f"{v['maxdd_median']:>7.0%}{v.get('random_median', np.nan):>8.0%}{v.get('random_p90', np.nan):>8.0%}")
    print(f"\nSo theo cặp với '{REFERENCE}' (cùng nhóm seed):")
    for c, p in r["paired_vs_reference"].items():
        print(f"  {c:<26} chênh trung vị {p['median_diff']:+.0%} (p10 {p['p10_diff']:+.0%}, p90 {p['p90_diff']:+.0%}), "
              f"thắng {p['a_wins']}/{p['groups']} nhóm, p = {p['sign_test_p']:.2f}")


if __name__ == "__main__":
    main()
