"""Giai đoạn 3 (thí nghiệm): so sánh các tổ hợp đề xuất ở cuối Giai đoạn 2.5.

Đề xuất 1: nhãn = lợi nhuận mở cửa t+1 → mở cửa t+1+giữ (áp dụng cho mọi thí nghiệm).
Đề xuất 2: giữ 10 hoặc 20 phiên thay vì 5.
Đề xuất 3: bộ lọc không còn là điều kiện mua; mô hình được chọn trong mọi mã an toàn.
Đề xuất 4: train trên mọi mã an toàn, không chỉ trên ứng viên của bộ lọc.

Mọi thí nghiệm: LightGBM walk-forward (settings.validation), 22 đặc trưng, nhãn = lợi nhuận > target.threshold.
Mỗi ngày mua mã có xác suất cao nhất trong tập được chọn, mô phỏng một vị thế như backtest bộ lọc
(vốn 2 triệu, lô 100, phí, T+2, không khớp khi trần/sàn cả phiên). So sánh trên cùng giai đoạn
ngoài mẫu với VN-Index và với chọn ngẫu nhiên trong nhóm an toàn có cùng thời gian giữ.

Chạy: python -m src.models.experiment
Đầu ra: reports/phase3_experiments.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src.backtest.run import metrics
from src.backtest.screener import _double, evaluate, forward_returns, load_panel
from src.config import get_path, get_settings
from src.features.build import FEATURES
from src.models.train import walk_forward_predict
from src.screener.scan import is_safe, safety_checks, scan_frame
from src.utils.logging import get_logger

log = get_logger(__name__)
RANDOM_SEEDS = 10
TOP_IMPORTANCE = 8

EXPERIMENTS = [
    {"name": "1", "hold": 5, "train": "cand", "pick": "cand", "note": "Chỉ đổi nhãn (mốc)"},
    {"name": "1+2 (10 phiên)", "hold": 10, "train": "cand", "pick": "cand", "note": "Nhãn mới, giữ 10 phiên"},
    {"name": "1+2 (20 phiên)", "hold": 20, "train": "cand", "pick": "cand", "note": "Nhãn mới, giữ 20 phiên"},
    {"name": "1+3", "hold": 5, "train": "cand", "pick": "safe", "note": "Chọn trong mọi mã an toàn"},
    {"name": "1+4", "hold": 5, "train": "safe", "pick": "cand", "note": "Train trên mọi mã an toàn"},
    {"name": "1+3+4", "hold": 5, "train": "safe", "pick": "safe", "note": "Train và chọn trong mọi mã an toàn"},
    {"name": "1+2+3+4 (20 phiên)", "hold": 20, "train": "safe", "pick": "safe", "note": "Như trên, giữ 20 phiên"},
]
SET_NAMES = {"cand": "ứng viên bộ lọc", "safe": "mọi mã an toàn"}


def prepare(features: pd.DataFrame, panel, settings: dict, holds: list[int]) -> pd.DataFrame:
    """Dòng đạt điều kiện an toàn, cột is_cand (ứng viên mua của bộ lọc), fwd_ret_h và label_h cho mỗi h.

    Cột nhìn về tương lai không được trùng tên đặc trưng: từng có lỗi lưu lợi nhuận tương lai vào
    "ret_5", đè lên đặc trưng ret_5 (lợi nhuận 5 phiên trước) và làm mô hình thấy trước nhãn.
    """
    safe = features[is_safe(safety_checks(features, settings))].reset_index(drop=True)
    scanned = scan_frame(features, settings)
    buy = scanned.loc[scanned["group"] == "buy", ["date", "symbol"]].assign(is_cand=True)
    data = safe.merge(buy, on=["date", "symbol"], how="left")
    data["is_cand"] = data["is_cand"].fillna(False).astype(bool)
    threshold = settings["target"]["threshold"]
    for h in holds:
        future_cols = {f"fwd_ret_{h}", f"label_{h}"}
        if future_cols & set(FEATURES) or future_cols & set(features.columns):
            raise ValueError(f"Cột tương lai trùng tên cột đã có: {future_cols & (set(FEATURES) | set(features.columns))}")
        ret = forward_returns(panel, data, h)["open_to_open"]
        data[f"fwd_ret_{h}"] = ret
        data[f"label_{h}"] = (ret > threshold).astype(float).where(ret.notna())
    return data


def _return_stats(r: pd.Series, round_trip: float) -> dict:
    r = r.dropna()
    return {"n": int(len(r)), "mean": float(r.mean()), "median": float(r.median()),
            "hit": float((r > 0).mean()), "net_mean": float(r.mean() - round_trip)}


def run_experiment(exp: dict, data: pd.DataFrame, probs: pd.Series, panel_oos, settings: dict,
                   random_totals: list[float], info: dict) -> dict:
    h = exp["hold"]
    costs = settings["costs"]
    round_trip = 2 * costs["fee_per_side"] + costs["sell_tax"]
    in_oos = probs.notna()
    pool = data[in_oos & (data["is_cand"] if exp["pick"] == "cand" else True)].assign(prob=probs[in_oos])
    cand = pool[["date", "symbol"]].assign(score=pool["prob"])
    top1 = pool.sort_values(["date", "prob"], ascending=[True, False]).groupby("date").head(1)
    labelled = pool[pool[f"label_{h}"].notna()]
    threshold = settings["model"]["prob_threshold"]

    base = evaluate(panel_oos, cand, settings, hold=h)
    return {
        **exp, "train_set": SET_NAMES[exp["train"]], "pick_set": SET_NAMES[exp["pick"]],
        "auc": float(roc_auc_score(labelled[f"label_{h}"], labelled["prob"])) if labelled[f"label_{h}"].nunique() > 1 else None,
        "pool_rows_per_day": float(pool.groupby("date").size().median()),
        "signal_top1": _return_stats(top1[f"fwd_ret_{h}"], round_trip),
        "signal_pool": _return_stats(pool[f"fwd_ret_{h}"], round_trip),
        "top1": base,
        "top1_double_costs": evaluate(panel_oos, cand, settings, _double(costs), hold=h),
        "above_threshold": {"prob_threshold": threshold,
                            **evaluate(panel_oos, cand[cand["score"] >= threshold], settings, hold=h)},
        "beats_random_share": float(np.mean([base["total_return"] > r for r in random_totals])),
        "importance_top": dict(list(info["importance"].items())[:TOP_IMPORTANCE]),
        "folds": info["folds"],
    }


def _print(report: dict) -> None:
    print(f"\nGiai đoạn ngoài mẫu {report['period'][0]} → {report['period'][1]}, vốn 2 triệu, mua mã xác suất cao nhất mỗi ngày")
    print(f"{'Thí nghiệm':<20}{'Giữ':>4}{'AUC':>6}{'Top1 TB':>9}{'sau phí':>9}{'Tập TB':>8}"
          f"{'Tổng':>9}{'CAGR':>7}{'MaxDD':>7}{'Lệnh':>6}{'Phí x2':>9}{'Bỏ top2':>9}{'>NN':>5}{'≥ngưỡng':>9}")
    for r in report["experiments"]:
        t, sq = r["top1"], r["signal_top1"]
        auc = f"{r['auc']:.3f}" if r["auc"] is not None else "-"
        print(f"{r['name']:<20}{r['hold']:>4}{auc:>6}{sq['mean']:>9.2%}{sq['net_mean']:>9.2%}"
              f"{r['signal_pool']['mean']:>8.2%}{t['total_return']:>9.1%}{t['cagr']:>7.1%}{t['max_drawdown']:>7.1%}"
              f"{t['n_trades']:>6}{r['top1_double_costs']['total_return']:>9.1%}{t['drop_top2_return']:>9.1%}"
              f"{r['beats_random_share']:>5.0%}{r['above_threshold']['total_return']:>9.1%}")
    print()
    for h, b in report["random"].items():
        print(f"{'Ngẫu nhiên an toàn':<20}{h:>4}{'':>6}{b['signal_mean']:>9.2%}{b['signal_mean'] - report['round_trip']:>9.2%}"
              f"{'':>8}{b['median']:>9.1%}   (p10 {b['p10']:.1%}, p90 {b['p90']:.1%})")
    v = report["vnindex_buy_hold"]
    print(f"{'VN-Index mua và giữ':<20}{'':>4}{'':>6}{'':>9}{'':>9}{'':>8}{v['total_return']:>9.1%}{v['cagr']:>7.1%}"
          f"{v['max_drawdown']:>7.1%}")
    print("\nTop1 TB: lợi nhuận trung bình (chưa phí) của mã xác suất cao nhất mỗi ngày, mua mở cửa t+1, giữ đủ phiên."
          "\nTập TB: trung bình của cả tập được chọn (mốc để so). Tổng/CAGR/MaxDD: mô phỏng một vị thế có phí."
          "\n>NN: tỉ lệ lần chạy ngẫu nhiên (cùng thời gian giữ) mà thí nghiệm thắng."
          f"\n≥ngưỡng: chỉ mua khi xác suất ≥ {report['prob_threshold']}, không thì đứng ngoài.")


def main() -> None:
    s = get_settings()
    raw = get_path("raw")
    features = pd.read_parquet(get_path("processed") / "features.parquet")
    prices = {sym: pd.read_parquet(raw / f"{sym}.parquet") for sym in features["symbol"].unique()}
    index_df = pd.read_parquet(raw / f"{s['market']['index']}.parquet")
    calendar = pd.DatetimeIndex(index_df["date"])
    calendar = calendar[(calendar >= features["date"].min()) & (calendar <= features["date"].max())]
    holds = sorted({e["hold"] for e in EXPERIMENTS})

    data = prepare(features, load_panel(prices, calendar), s, holds)
    log.info("%d dòng an toàn, %d dòng là ứng viên bộ lọc", len(data), int(data["is_cand"].sum()))

    cache: dict[tuple[str, int], tuple[pd.Series, dict]] = {}
    for exp in EXPERIMENTS:
        key = (exp["train"], exp["hold"])
        if key not in cache:
            log.info("Train walk-forward: tập %s, giữ %d phiên", SET_NAMES[key[0]], key[1])
            mask = data["is_cand"] if key[0] == "cand" else pd.Series(True, index=data.index)
            cache[key] = walk_forward_predict(data, FEATURES, f"label_{key[1]}", mask, s["validation"],
                                              gap=key[1] + 1, random_state=s["model"]["random_state"])

    oos_start = min(p.dropna().index.map(data["date"]).min() for p, _ in cache.values())
    panel_oos = load_panel(prices, calendar[calendar >= oos_start])
    oos_safe = data[data["date"] >= oos_start]
    costs = s["costs"]
    round_trip = 2 * costs["fee_per_side"] + costs["sell_tax"]

    random = {}
    for h in holds:
        totals = []
        for seed in range(RANDOM_SEEDS):
            cand = oos_safe[["date", "symbol"]].assign(score=np.random.default_rng(seed).random(len(oos_safe)))
            totals.append(evaluate(panel_oos, cand, s, hold=h)["total_return"])
        random[h] = {"totals": totals, "median": float(np.median(totals)), "p10": float(np.percentile(totals, 10)),
                     "p90": float(np.percentile(totals, 90)), "signal_mean": float(oos_safe[f"fwd_ret_{h}"].mean())}

    results = []
    for exp in EXPERIMENTS:
        probs, info = cache[(exp["train"], exp["hold"])]
        log.info("Đánh giá %s", exp["name"])
        results.append(run_experiment(exp, data, probs, panel_oos, s, random[exp["hold"]]["totals"], info))

    idx = index_df.set_index("date")["close"].reindex(panel_oos.dates).ffill()
    vnindex = metrics(idx / idx.iloc[0], pd.DataFrame(columns=["net_return"]))
    report = {
        "generated_at": pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds"),
        "period": [f"{panel_oos.dates[0]:%Y-%m-%d}", f"{panel_oos.dates[-1]:%Y-%m-%d}"],
        "round_trip": round_trip, "prob_threshold": s["model"]["prob_threshold"],
        "label": f"open[t+1+giữ] / open[t+1] - 1 > {s['target']['threshold']}",
        "experiments": results,
        "random": {str(h): {k: v for k, v in r.items() if k != "totals"} for h, r in random.items()},
        "vnindex_buy_hold": vnindex,
    }
    _print(report)
    out = get_path("reports") / "phase3_experiments.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    log.info("Đã ghi %s", out)


if __name__ == "__main__":
    main()
