"""Chạy nghiên cứu R1–R4 và các tổ hợp. Xem docs/RESEARCH_PLAN.md.

python -m src.research.run data      tính yếu tố + lợi nhuận tương lai → data/processed/research.parquet
python -m src.research.run factors   R1: phân tích từng yếu tố, chọn yếu tố trong mẫu, yếu tố tổng hợp
python -m src.research.run model     R2: mô hình xếp hạng (lâu, vài chục phút)
python -m src.research.run combos    R3 + R4: mọi tín hiệu × lưới danh mục × lớp rủi ro, ngoài mẫu
python -m src.research.run all       chạy tất cả theo thứ tự

Kết quả: reports/research/*.json
"""
from __future__ import annotations

import argparse
import itertools
import json

import numpy as np
import pandas as pd

from src.backtest.run import metrics
from src.backtest.screener import forward_returns, load_panel
from src.config import get_path, get_settings
from src.features.build import FEATURES
from src.models.timing import market_features
from src.research.analysis import analyze_factor
from src.research.factors import FACTOR_NAMES, FACTORS, compute_factors
from src.research.model import rank_label, walk_forward_rank
from src.research.portfolio import deflated_sharpe, simulate_topk
from src.utils.logging import get_logger

log = get_logger(__name__)
IS_END = pd.Timestamp("2021-03-22")          # = phiên đầu giai đoạn ngoài mẫu của walk-forward 3 năm
HORIZONS = [5, 10, 20]
SELECT_HORIZONS = [10, 20]
MODEL_HORIZONS = [10, 20]
MODEL_SEEDS = [1, 2, 3]
TOP_SINGLE = 5
GRID = {"k": [1, 5, 10], "rebalance": [5, 10, 20], "buffer": [1, 2]}
RANDOM_SEEDS = 5
SLIPPAGES = {"base": 0.002, "none": 0.0, "high": 0.005}
PRIOR = {f: FACTORS[f].sign for f in FACTOR_NAMES}   # chiều kỳ vọng từ nghiên cứu, ghi trước khi chạy


def _out(name: str):
    path = get_path("reports") / "research"
    path.mkdir(parents=True, exist_ok=True)
    return path / name


def _write(name: str, obj) -> None:
    _out(name).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    log.info("Đã ghi %s", _out(name))


def load_inputs(s: dict) -> dict:
    raw = get_path("raw")
    features = pd.read_parquet(get_path("processed") / "features.parquet")
    end = features["date"].max()
    prices = {sym: pd.read_parquet(raw / f"{sym}.parquet") for sym in features["symbol"].unique()}
    index_df = pd.read_parquet(raw / f"{s['market']['index']}.parquet")
    calendar = pd.DatetimeIndex(index_df["date"])
    calendar = calendar[(calendar >= features["date"].min()) & (calendar <= end)]
    extra = {}
    for key in ["target", "vehicle"]:
        path = raw / f"{s['timing'][key]}.parquet"
        if path.exists():
            df = pd.read_parquet(path)
            extra[key] = df[df["date"] <= end]
    return {"features": features, "prices": prices, "index": index_df, "calendar": calendar, **extra}


# ---------------------------------------------------------------- data

def build_dataset(inp: dict, s: dict) -> pd.DataFrame:
    uni = s["universe"]
    f = inp["features"]
    universe = f[(f["avg_value20"] >= uni["min_avg_value_20d"]) & (f["listed_sessions"] >= uni["min_listed_sessions"])]
    assert not set(FACTOR_NAMES) & set(FEATURES), "tên yếu tố trùng tên đặc trưng"
    factors = compute_factors(inp["prices"], inp["calendar"])
    data = universe[["date", "symbol", "close", *FEATURES]].merge(factors, on=["date", "symbol"], how="left")
    panel = load_panel(inp["prices"], inp["calendar"])
    for h in HORIZONS:
        data[f"fwd_ret_{h}"] = forward_returns(panel, data, h)["open_to_open"]
    return data.reset_index(drop=True)


def load_dataset() -> pd.DataFrame:
    return pd.read_parquet(get_path("processed") / "research.parquet")


# ---------------------------------------------------------------- R1

def composite(data: pd.DataFrame, chosen: dict[str, int]) -> pd.Series:
    """Trung bình thứ hạng phần trăm trong ngày của các yếu tố (đã nhân chiều); cần ≥ một nửa yếu tố có giá trị."""
    ranks = pd.DataFrame({f: (d * data[f]).groupby(data["date"]).rank(pct=True) for f, d in chosen.items()})
    return ranks.mean(axis=1).where(ranks.notna().sum(axis=1) >= max(1, len(chosen) / 2))


def run_factors(data: pd.DataFrame, s: dict) -> dict:
    costs = s["costs"]
    rt = 2 * costs["fee_per_side"] + costs["sell_tax"]
    end = data["date"].max() + pd.Timedelta(days=1)
    periods = {"in_sample": (data["date"].min(), IS_END), "out_of_sample": (IS_END, end)}
    results = {}
    for f in FACTOR_NAMES:
        log.info("R1: %s", f)
        results[f] = analyze_factor(data, f, HORIZONS, rt, periods)

    selection = {}
    for h in SELECT_HORIZONS:
        chosen = {}
        for f in FACTOR_NAMES:
            r = results[f]["in_sample"][str(h)]
            if abs(r["t_stat"]) >= 2 and r["best_side_net"] > 0:
                chosen[f] = 1 if r["ic_mean"] > 0 else -1
        selection[str(h)] = chosen
        if len(chosen) >= 2:
            name = f"composite_{h}"
            data[name] = composite(data, chosen)
            results[name] = analyze_factor(data, name, HORIZONS, rt, periods)
    # Tổng hợp theo chiều kỳ vọng ghi sẵn trong FACTORS (không chọn bằng dữ liệu): hợp lệ ở cả hai giai đoạn.
    data["composite_prior"] = composite(data, PRIOR)
    results["composite_prior"] = analyze_factor(data, "composite_prior", HORIZONS, rt, periods)
    report = {"periods": {k: [f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}"] for k, (a, b) in periods.items()},
              "round_trip": rt, "factors": {f: {"group": FACTORS[f].group, "description": FACTORS[f].description,
                                                "expected_sign": FACTORS[f].sign} for f in FACTOR_NAMES},
              "results": results, "selection": selection}
    _write("factors.json", report)
    _print_factors(report)
    return report


def _print_factors(report: dict) -> None:
    for h in ["5", "20"]:
        print(f"\nR1 – giữ {h} phiên. IC: RankIC TB; t: t-stat mẫu không chồng lấn; Ròng/năm: nhóm tốt nhất "
              "vượt trội trung bình tập mã sau phí, năm hoá; Đổi: tỉ lệ mã nhóm tốt nhất bị thay mỗi kỳ")
        print(f"{'':<14}{'Trong mẫu 2018–2021':>40}  {'Ngoài mẫu 2021–2026':>40}")
        print(f"{'Yếu tố':<14}" + f"{'IC':>8}{'t':>7}{'IC>0':>7}{'Ròng/năm':>10}{'Đổi':>8}" * 2)
        for f, res in report["results"].items():
            row = f"{f:<14}"
            for p in ["in_sample", "out_of_sample"]:
                r = res[p][h]
                row += (f"{r['ic_mean']:>8.3f}{r['t_stat']:>7.1f}{r['ic_pos']:>7.0%}"
                        f"{r['best_side_net_annual']:>10.1%}{r['top_turnover']:>8.0%}")
            print(row)
    for h, chosen in report["selection"].items():
        print(f"Chọn trong mẫu cho {h} phiên: " + (", ".join(f"{f}({'+' if d > 0 else '−'})" for f, d in chosen.items()) or "không có"))


# ---------------------------------------------------------------- R2

def run_model(data: pd.DataFrame, s: dict) -> dict:
    cols = FEATURES + FACTOR_NAMES
    report = {}
    scores = data[["date", "symbol"]].copy()
    for h in MODEL_HORIZONS:
        label = f"rank_label_{h}"
        data[label] = rank_label(data, f"fwd_ret_{h}")
        log.info("R2: mô hình xếp hạng %d phiên, %d seed", h, len(MODEL_SEEDS))
        score, info = walk_forward_rank(data, cols, label, s["validation"], gap=h + 1, seeds=MODEL_SEEDS)
        scores[f"model_{h}"] = score
        report[str(h)] = {"folds": info["folds"], "importance_top": dict(list(info["importance"].items())[:12])}
    scores.to_parquet(get_path("processed") / "research_model.parquet", index=False)

    costs = s["costs"]
    rt = 2 * costs["fee_per_side"] + costs["sell_tax"]
    end = data["date"].max() + pd.Timedelta(days=1)
    merged = data.merge(scores, on=["date", "symbol"])
    for h in MODEL_HORIZONS:
        report[str(h)]["analysis"] = analyze_factor(merged, f"model_{h}", HORIZONS, rt,
                                                    {"out_of_sample": (IS_END, end)})["out_of_sample"]
    _write("model.json", report)
    for h in MODEL_HORIZONS:
        print(f"\nR2 – mô hình {h} phiên, ngoài mẫu:")
        for hh, r in report[str(h)]["analysis"].items():
            print(f"  giữ {hh:>2}: IC {r['ic_mean']:.3f} (t {r['t_stat']:.1f}, IC>0 {r['ic_pos']:.0%}), "
                  f"nhóm tốt nhất ròng/năm {r['best_side_net_annual']:.1%}, đổi {r['top_turnover']:.0%}")
        print("  đặc trưng quan trọng: " + ", ".join(f"{k} {v:.0%}" for k, v in list(report[str(h)]["importance_top"].items())[:6]))
    return report


# ---------------------------------------------------------------- R3 + R4

def overlays(inp: dict, s: dict) -> dict[str, pd.Series | None]:
    out = {"none": None}
    if "target" in inp:
        close = inp["target"].set_index("date")["close"]
        out[f"{s['timing']['target']}>MA200"] = close > close.rolling(200).mean()
    market = market_features(inp["features"], inp["index"])
    out["breadth>50%"] = market["breadth_ma20"] > 0.5
    return out


def _metrics(equity: pd.Series, capital: float, trades: pd.DataFrame) -> dict:
    m = metrics(equity / capital, trades)
    last = equity.groupby(equity.index.year).last()
    prev = pd.concat([pd.Series([capital], index=[last.index[0] - 1]), last]).shift(1).iloc[1:]
    m["yearly"] = {str(y): float(last[y] / prev[y] - 1) for y in last.index}
    return m


def run_combos(data: pd.DataFrame, inp: dict, s: dict, factor_report: dict) -> dict:
    capital, costs = s["capital"]["amount"], s["costs"]
    oos = data[data["date"] >= IS_END].copy()
    panel = load_panel(inp["prices"], inp["calendar"][inp["calendar"] >= IS_END])

    signals: dict[str, pd.Series] = {}
    singles: dict[str, tuple[int, float]] = {}
    for h, chosen in factor_report["selection"].items():
        for f, d in chosen.items():
            t = abs(factor_report["results"][f]["in_sample"][h]["t_stat"])
            if f not in singles or t > singles[f][1]:
                singles[f] = (d, t)
    for f in sorted(singles, key=lambda x: singles[x][1], reverse=True)[:TOP_SINGLE]:
        d = singles[f][0]
        signals[f"{f}({'+' if d > 0 else '−'})"] = d * oos[f]
    for h, chosen in factor_report["selection"].items():
        if len(chosen) >= 2:
            signals[f"composite_{h}"] = composite(oos, chosen)
    signals["composite_prior"] = composite(oos, PRIOR)
    model_path = get_path("processed") / "research_model.parquet"
    if model_path.exists():
        m = oos[["date", "symbol"]].merge(pd.read_parquet(model_path), on=["date", "symbol"], how="left")
        for h in MODEL_HORIZONS:
            if f"model_{h}" in m:
                signals[f"model_{h}"] = pd.Series(m[f"model_{h}"].to_numpy(), index=oos.index)
    rng = np.random.default_rng(0)
    randoms = {f"random_{i}": pd.Series(rng.random(len(oos)), index=oos.index) for i in range(RANDOM_SEEDS)}

    ovl = overlays(inp, s)
    configs = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())]

    def run_one(score: pd.Series, cfg: dict, overlay_name: str, slippage: float):
        sc = oos[["date", "symbol"]].assign(score=score).dropna(subset=["score"])
        eq, trades, stats = simulate_topk(panel, sc, capital, costs, cfg["k"], cfg["rebalance"], cfg["buffer"],
                                          odd_slippage=slippage, overlay=ovl[overlay_name])
        return eq, {**_metrics(eq, capital, trades), **stats}

    random_totals: dict[tuple, list[float]] = {}
    for (name, score), cfg, o in itertools.product(randoms.items(), configs, ovl):
        _, r = run_one(score, cfg, o, SLIPPAGES["base"])
        random_totals.setdefault((cfg["k"], cfg["rebalance"], cfg["buffer"], o), []).append(r["total_return"])
    log.info("Đã chạy %d danh mục ngẫu nhiên", sum(len(v) for v in random_totals.values()))

    trials, daily = [], {}
    for (name, score), cfg, o in itertools.product(signals.items(), configs, ovl):
        eq, r = run_one(score, cfg, o, SLIPPAGES["base"])
        key = (cfg["k"], cfg["rebalance"], cfg["buffer"], o)
        rets = eq.pct_change().dropna()
        trials.append({"signal": name, **cfg, "overlay": o, **r, "daily_sr": float(rets.mean() / rets.std()),
                       "beats_random": float(np.mean([r["total_return"] > t for t in random_totals[key]])),
                       "random_median": float(np.median(random_totals[key]))})
        daily[len(trials) - 1] = rets
    log.info("Đã chạy %d tổ hợp", len(trials))

    srs = [t["daily_sr"] for t in trials]
    for idx, t in enumerate(trials):
        t["deflated_sharpe"] = deflated_sharpe(daily[idx], srs)

    bench = benchmarks(inp, panel, oos, capital)
    vn30, etf = bench["VN30 mua giữ"]["total_return"], bench.get("ETF mua giữ", {}).get("total_return", -np.inf)
    ranked = sorted(range(len(trials)), key=lambda i: trials[i]["deflated_sharpe"], reverse=True)
    for i in ranked[:10]:
        t = trials[i]
        cfg = {k: t[k] for k in GRID}
        t["slippage_none"] = run_one(signals[t["signal"]], cfg, t["overlay"], SLIPPAGES["none"])[1]["total_return"]
        t["slippage_high"] = run_one(signals[t["signal"]], cfg, t["overlay"], SLIPPAGES["high"])[1]["total_return"]
    for t in trials:
        yearly = list(t["yearly"].values())
        t["criteria"] = {
            "beats_vn30_and_etf": bool(t["total_return"] > max(vn30, etf)),
            "beats_80pct_random": bool(t["beats_random"] >= 0.8),
            "deflated_sharpe_95": bool(t["deflated_sharpe"] >= 0.95),
            "positive_high_slippage": bool(t.get("slippage_high", -1) > 0) if "slippage_high" in t else None,
            "not_one_year": bool(sum(yearly) - max(yearly) > 0) if yearly else False,
            "maxdd_below_15": bool(t["max_drawdown"] < 0.15),
        }
    report = {"period": [f"{panel.dates[0]:%Y-%m-%d}", f"{panel.dates[-1]:%Y-%m-%d}"], "n_trials": len(trials),
              "grid": GRID, "overlays": list(ovl), "slippage": SLIPPAGES, "benchmarks": bench,
              "random_seeds": RANDOM_SEEDS, "trials": trials}
    _write("combos.json", report)
    _print_combos(report)
    return report


def benchmarks(inp: dict, panel, oos: pd.DataFrame, capital: float) -> dict:
    out = {}
    for key, label in [("target", "VN30 mua giữ"), ("vehicle", "ETF mua giữ")]:
        if key in inp:
            px = inp[key].set_index("date")["close"]
            px = px[px.index >= panel.dates[0]]
            out[label] = {**_metrics(px / px.iloc[0] * capital, capital, pd.DataFrame(columns=["net_return"])),
                          "start": f"{px.index[0]:%Y-%m-%d}"}
    close = pd.DataFrame(panel.close_ffill, index=panel.dates, columns=list(panel.col))
    members = oos.pivot_table(index="date", columns="symbol", values="close", aggfunc="size").notna()
    rets = close.pct_change().where(members.reindex(index=close.index, columns=close.columns).shift(1).fillna(False))
    ew = (1 + rets.mean(axis=1).fillna(0)).cumprod() * capital
    out["Đều trọng số tập mã (tham khảo, không phí)"] = _metrics(ew, capital, pd.DataFrame(columns=["net_return"]))
    return out


def _print_combos(report: dict) -> None:
    trials = report["trials"]
    print(f"\nTổ hợp R3 × R4, ngoài mẫu {report['period'][0]} → {report['period'][1]}, vốn 2 triệu, "
          f"{report['n_trials']} lần thử (không tính {report['random_seeds']} seed ngẫu nhiên mỗi cấu hình)")
    for name, b in report["benchmarks"].items():
        print(f"  {name:<44}{b['total_return']:>8.1%}  CAGR {b['cagr']:.1%}  MaxDD {b['max_drawdown']:.1%}")
    head = (f"{'Tín hiệu':<18}{'k':>3}{'R':>4}{'đệm':>4} {'rủi ro':<12}{'Tổng':>8}{'CAGR':>7}{'MaxDD':>7}{'Sharpe':>7}"
            f"{'Đổi/năm':>8}{'Phí/năm':>8}{'>NN':>5}{'DSR':>6}")
    print("\nCấu hình tốt nhất của mỗi tín hiệu (theo Deflated Sharpe):")
    print(head)
    best = {}
    for t in trials:
        if t["signal"] not in best or t["deflated_sharpe"] > best[t["signal"]]["deflated_sharpe"]:
            best[t["signal"]] = t
    for t in sorted(best.values(), key=lambda x: -x["deflated_sharpe"]):
        print(_trial_row(t))
    print("\n10 lần thử tốt nhất (theo Deflated Sharpe), kèm kiểm tra trượt giá lô lẻ 0% / 0,5%:")
    print(head + f"{'trượt 0':>9}{'trượt .5%':>10}")
    for t in sorted(trials, key=lambda x: -x["deflated_sharpe"])[:10]:
        print(_trial_row(t) + f"{t.get('slippage_none', float('nan')):>9.1%}{t.get('slippage_high', float('nan')):>10.1%}")
    print("\nTrung bình theo từng tham số (mọi tín hiệu, tổng lợi nhuận):")
    df = pd.DataFrame(trials)
    for col in ["k", "rebalance", "buffer", "overlay"]:
        g = df.groupby(col)[["total_return", "max_drawdown", "costs_per_year"]].median()
        print(f"  {col}: " + "; ".join(f"{i}: {r.total_return:.1%} (MaxDD {r.max_drawdown:.0%}, phí {r.costs_per_year:.1%}/năm)"
                                     for i, r in g.iterrows()))
    core = ["beats_vn30_and_etf", "beats_80pct_random", "deflated_sharpe_95", "not_one_year"]
    passed = [t for t in trials if all(t["criteria"][c] for c in core)]
    print(f"\nĐạt 4 tiêu chí cốt lõi (thắng VN30 và ETF, thắng ≥80% ngẫu nhiên, DSR ≥ 0,95, không phụ thuộc "
          f"1 năm): {len(passed)}/{len(trials)} lần thử")
    for t in passed[:10]:
        print(_trial_row(t) + f"  trượt 0,5%: {t.get('slippage_high', float('nan')):.1%}")


def _trial_row(t: dict) -> str:
    return (f"{t['signal']:<18}{t['k']:>3}{t['rebalance']:>4}{t['buffer']:>4} {t['overlay']:<12}{t['total_return']:>8.1%}"
            f"{t['cagr']:>7.1%}{t['max_drawdown']:>7.1%}{t['sharpe']:>7.2f}{t['turnover_per_year']:>8.1f}"
            f"{t['costs_per_year']:>8.1%}{t['beats_random']:>5.0%}{t['deflated_sharpe']:>6.2f}")


# ---------------------------------------------------------------- kiểm tra độ bền

ROBUST_FAMILY = {"signal": "model_10", "k": [5, 10], "rebalance": [10, 20], "buffer": [2]}
ROBUST_ALT_SEEDS = [4, 5, 6]
ROBUST_RANDOM_SEEDS = 30


def run_robustness(data: pd.DataFrame, inp: dict, s: dict) -> dict:
    """Kiểm tra họ cấu hình ROBUST_FAMILY (khai báo trước) qua: seed mô hình khác, trượt giá, 30 danh mục
    ngẫu nhiên, từng năm so với VN30, chỉ lô chẵn."""
    capital, costs = s["capital"]["amount"], s["costs"]
    h = int(ROBUST_FAMILY["signal"].split("_")[1])
    oos = data[data["date"] >= IS_END].copy()
    panel = load_panel(inp["prices"], inp["calendar"][inp["calendar"] >= IS_END])
    ovl = overlays(inp, s)

    base = oos[["date", "symbol"]].merge(pd.read_parquet(get_path("processed") / "research_model.parquet"),
                                         on=["date", "symbol"], how="left")[ROBUST_FAMILY["signal"]]
    label = f"rank_label_{h}"
    data[label] = rank_label(data, f"fwd_ret_{h}")
    log.info("Độ bền: train lại %s với seed %s", ROBUST_FAMILY["signal"], ROBUST_ALT_SEEDS)
    alt, _ = walk_forward_rank(data, FEATURES + FACTOR_NAMES, label, s["validation"], gap=h + 1,
                               seeds=ROBUST_ALT_SEEDS)
    variants = {"seed 1-3": pd.Series(base.to_numpy(), index=oos.index),
                "seed 4-6": alt.loc[oos.index]}

    target = inp["target"].set_index("date")["close"]
    target = target[target.index >= panel.dates[0]]
    vn30_yearly = _metrics(target / target.iloc[0] * capital, capital, pd.DataFrame(columns=["net_return"]))["yearly"]

    def sim(score, k, r, b, o, slip=SLIPPAGES["base"], odd=True):
        sc = oos[["date", "symbol"]].assign(score=score).dropna(subset=["score"])
        eq, trades, stats = simulate_topk(panel, sc, capital, costs, k, r, b, odd_lot=odd, odd_slippage=slip,
                                          overlay=ovl[o])
        return {**_metrics(eq, capital, trades), **stats}

    rng = np.random.default_rng(123)
    randoms = [pd.Series(rng.random(len(oos)), index=oos.index) for _ in range(ROBUST_RANDOM_SEEDS)]
    rows = []
    for k, r, b, o in itertools.product(ROBUST_FAMILY["k"], ROBUST_FAMILY["rebalance"], ROBUST_FAMILY["buffer"], ovl):
        rand = [sim(x, k, r, b, o)["total_return"] for x in randoms]
        for vname, score in variants.items():
            m = sim(score, k, r, b, o)
            rows.append({"variant": vname, "k": k, "rebalance": r, "buffer": b, "overlay": o,
                         "total_return": m["total_return"], "cagr": m["cagr"], "max_drawdown": m["max_drawdown"],
                         "sharpe": m["sharpe"], "costs_per_year": m["costs_per_year"],
                         "slippage_none": sim(score, k, r, b, o, slip=0.0)["total_return"],
                         "slippage_high": sim(score, k, r, b, o, slip=SLIPPAGES["high"])["total_return"],
                         "round_lots_only": sim(score, k, r, b, o, odd=False)["total_return"],
                         "random_pct": float(np.mean([m["total_return"] > x for x in rand])),
                         "random_p50": float(np.median(rand)), "random_p90": float(np.percentile(rand, 90)),
                         "years_beat_vn30": sum(m["yearly"].get(y, -9) > v for y, v in vn30_yearly.items()),
                         "years": len(vn30_yearly), "yearly": m["yearly"]})
            log.info("%s k=%d R=%d %s: %.1f%%", vname, k, r, o, m["total_return"] * 100)
    report = {"family": ROBUST_FAMILY, "vn30_total": float(target.iloc[-1] / target.iloc[0] - 1),
              "vn30_yearly": vn30_yearly, "rows": rows}
    _write("robustness.json", report)
    df = pd.DataFrame(rows)
    print(f"\nĐộ bền họ {ROBUST_FAMILY['signal']} (đệm 2), ngoài mẫu. VN30 mua giữ: {report['vn30_total']:.1%}")
    print(f"{'biến thể':<9}{'k':>3}{'R':>4} {'rủi ro':<12}{'Tổng':>8}{'MaxDD':>7}{'Sharpe':>7}{'trượt0':>8}"
          f"{'trượt.5%':>9}{'lô chẵn':>9}{'>30NN':>7}{'NN p90':>8}{'năm>VN30':>9}")
    for r in rows:
        print(f"{r['variant']:<9}{r['k']:>3}{r['rebalance']:>4} {r['overlay']:<12}{r['total_return']:>8.1%}"
              f"{r['max_drawdown']:>7.1%}{r['sharpe']:>7.2f}{r['slippage_none']:>8.1%}{r['slippage_high']:>9.1%}"
              f"{r['round_lots_only']:>9.1%}{r['random_pct']:>7.0%}{r['random_p90']:>8.1%}"
              f"{r['years_beat_vn30']:>5}/{r['years']}")
    print("\nNăm (trung vị của họ, seed 1-3) so với VN30: " + ", ".join(
        f"{y}: {np.median([r['yearly'].get(y, np.nan) for r in rows if r['variant'] == 'seed 1-3']):.0%} / {v:.0%}"
        for y, v in vn30_yearly.items()))
    for vname in variants:
        d = df[df["variant"] == vname]
        print(f"{vname}: thắng VN30 ở {(d['total_return'] > report['vn30_total']).sum()}/{len(d)} cấu hình; "
              f"vẫn thắng khi trượt 0,5%: {(d['slippage_high'] > report['vn30_total']).sum()}/{len(d)}")
    return report


LARGECAP_N = 50


def run_largecap(data: pd.DataFrame, inp: dict, s: dict) -> dict:
    """Phát sinh từ kết quả độ bền: chỉ chọn trong LARGECAP_N mã thanh khoản cao nhất mỗi ngày (gần VN30),
    để tập mã và mốc so sánh cùng loại. Cùng họ cấu hình, cùng mô hình model_10 (seed 1-3)."""
    capital, costs = s["capital"]["amount"], s["costs"]
    oos = data[data["date"] >= IS_END].copy()
    oos = oos[oos.groupby("date")["avg_value20"].rank(ascending=False) <= LARGECAP_N]
    panel = load_panel(inp["prices"], inp["calendar"][inp["calendar"] >= IS_END])
    ovl = overlays(inp, s)
    score = oos[["date", "symbol"]].merge(pd.read_parquet(get_path("processed") / "research_model.parquet"),
                                          on=["date", "symbol"], how="left")["model_10"].to_numpy()
    score = pd.Series(score, index=oos.index)
    target = inp["target"].set_index("date")["close"]
    target = target[target.index >= panel.dates[0]]
    vn30 = _metrics(target / target.iloc[0] * capital, capital, pd.DataFrame(columns=["net_return"]))
    ew = benchmarks(inp, panel, oos, capital)["Đều trọng số tập mã (tham khảo, không phí)"]

    def sim(sc_series, k, r, o, slip=SLIPPAGES["base"]):
        sc = oos[["date", "symbol"]].assign(score=sc_series).dropna(subset=["score"])
        eq, trades, stats = simulate_topk(panel, sc, capital, costs, k, r, 2, odd_slippage=slip, overlay=ovl[o])
        return {**_metrics(eq, capital, trades), **stats}

    rng = np.random.default_rng(7)
    randoms = [pd.Series(rng.random(len(oos)), index=oos.index) for _ in range(ROBUST_RANDOM_SEEDS)]
    rows = []
    for k, r, o in itertools.product([5, 10], [10, 20], ovl):
        m = sim(score, k, r, o)
        rand = [sim(x, k, r, o)["total_return"] for x in randoms]
        rows.append({"k": k, "rebalance": r, "overlay": o, "total_return": m["total_return"],
                     "max_drawdown": m["max_drawdown"], "sharpe": m["sharpe"], "costs_per_year": m["costs_per_year"],
                     "slippage_high": sim(score, k, r, o, SLIPPAGES["high"])["total_return"],
                     "random_pct": float(np.mean([m["total_return"] > x for x in rand])),
                     "random_p50": float(np.median(rand)),
                     "years_beat_vn30": sum(m["yearly"].get(y, -9) > v for y, v in vn30["yearly"].items()),
                     "yearly": m["yearly"]})
        log.info("Mã lớn k=%d R=%d %s: %.1f%%", k, r, o, m["total_return"] * 100)
    report = {"top_n": LARGECAP_N, "vn30": vn30, "equal_weight_top_n": ew, "rows": rows}
    _write("largecap.json", report)
    print(f"\nChỉ chọn trong {LARGECAP_N} mã thanh khoản cao nhất. VN30 mua giữ {vn30['total_return']:.1%} "
          f"(MaxDD {vn30['max_drawdown']:.1%}); đều trọng số {LARGECAP_N} mã (không phí) {ew['total_return']:.1%}")
    print(f"{'k':>3}{'R':>4} {'rủi ro':<12}{'Tổng':>8}{'MaxDD':>7}{'Sharpe':>7}{'Phí/năm':>8}{'trượt.5%':>9}"
          f"{'>30NN':>7}{'NN p50':>8}{'năm>VN30':>9}")
    for r in rows:
        print(f"{r['k']:>3}{r['rebalance']:>4} {r['overlay']:<12}{r['total_return']:>8.1%}{r['max_drawdown']:>7.1%}"
              f"{r['sharpe']:>7.2f}{r['costs_per_year']:>8.1%}{r['slippage_high']:>9.1%}{r['random_pct']:>7.0%}"
              f"{r['random_p50']:>8.1%}{r['years_beat_vn30']:>5}/{len(vn30['yearly'])}")
    print("Năm (trung vị) so với VN30: " + ", ".join(
        f"{y}: {np.median([r['yearly'].get(y, np.nan) for r in rows]):.0%} / {v:.0%}" for y, v in vn30["yearly"].items()))
    return report


CAPITALS = [2e6, 10e6, 30e6, 100e6]
CAPITAL_RANDOM_SEEDS = 10


def run_capital(data: pd.DataFrame, inp: dict, s: dict) -> dict:
    """Họ model_10 (k {5,10}, R {10,20}, đệm 2, 3 lớp rủi ro) với nhiều mức vốn, CHỈ lô chẵn, không trượt giá lô lẻ."""
    costs = s["costs"]
    oos = data[data["date"] >= IS_END].copy()
    panel = load_panel(inp["prices"], inp["calendar"][inp["calendar"] >= IS_END])
    ovl = overlays(inp, s)
    score = pd.Series(oos[["date", "symbol"]].merge(pd.read_parquet(get_path("processed") / "research_model.parquet"),
                                                    on=["date", "symbol"], how="left")["model_10"].to_numpy(), index=oos.index)
    target = inp["target"].set_index("date")["close"]
    target = target[target.index >= panel.dates[0]]
    vn30 = float(target.iloc[-1] / target.iloc[0] - 1)
    rng = np.random.default_rng(11)
    randoms = [pd.Series(rng.random(len(oos)), index=oos.index) for _ in range(CAPITAL_RANDOM_SEEDS)]

    def sim(sc, cap, k, r, o):
        x = oos[["date", "symbol"]].assign(score=sc).dropna(subset=["score"])
        eq, trades, st = simulate_topk(panel, x, cap, costs, k, r, 2, odd_lot=False, odd_slippage=0.0, overlay=ovl[o])
        return {**_metrics(eq, cap, trades), **st}

    rows = []
    for cap, k, r, o in itertools.product(CAPITALS, [5, 10], [10, 20], ovl):
        m = sim(score, cap, k, r, o)
        rand = [sim(x, cap, k, r, o)["total_return"] for x in randoms]
        rows.append({"capital": cap, "k": k, "rebalance": r, "overlay": o, "total_return": m["total_return"],
                     "max_drawdown": m["max_drawdown"], "sharpe": m["sharpe"], "avg_positions": m["avg_positions"],
                     "costs_per_year": m["costs_per_year"], "random_pct": float(np.mean([m["total_return"] > x for x in rand])),
                     "random_p50": float(np.median(rand)), "yearly": m["yearly"]})
        log.info("Vốn %.0f tr k=%d R=%d %s: %.1f%%", cap / 1e6, k, r, o, m["total_return"] * 100)
    _write("capital.json", {"vn30_total": vn30, "rows": rows})
    df = pd.DataFrame(rows)
    print(f"\nHọ model_10, chỉ lô chẵn, không trượt giá lô lẻ. VN30 mua giữ {vn30:.1%}")
    print(f"{'Vốn':>6}{'k':>3}{'R':>4} {'rủi ro':<12}{'Tổng':>8}{'MaxDD':>7}{'Sharpe':>7}{'Số mã TB':>9}{'Phí/năm':>8}{'>NN':>5}{'NN p50':>8}")
    for r in rows:
        print(f"{r['capital']/1e6:>5.0f}tr{r['k']:>3}{r['rebalance']:>4} {r['overlay']:<12}{r['total_return']:>8.1%}"
              f"{r['max_drawdown']:>7.1%}{r['sharpe']:>7.2f}{r['avg_positions']:>9.1f}{r['costs_per_year']:>8.1%}"
              f"{r['random_pct']:>5.0%}{r['random_p50']:>8.1%}")
    print("\nTóm tắt theo vốn:")
    for cap, g in df.groupby("capital"):
        print(f"  {cap/1e6:>4.0f} triệu: trung vị {g.total_return.median():.1%}, thắng VN30 {(g.total_return > vn30).sum()}/{len(g)}, "
              f"MaxDD trung vị {g.max_drawdown.median():.0%}, số mã TB {g.avg_positions.mean():.1f}, thắng NN trung vị {g.random_pct.median():.0%}")
    return {"rows": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description="Nghiên cứu R1–R4")
    parser.add_argument("stage", choices=["data", "factors", "model", "combos", "robust", "largecap", "capital", "all"])
    args = parser.parse_args()
    s = get_settings()
    inp = load_inputs(s)
    path = get_path("processed") / "research.parquet"
    if args.stage in ("data", "all") or not path.exists():
        data = build_dataset(inp, s)
        data.to_parquet(path, index=False)
        log.info("Dữ liệu nghiên cứu: %d dòng, %d mã", len(data), data["symbol"].nunique())
    else:
        data = load_dataset()
    if args.stage == "data":
        return
    factor_report = None
    if args.stage in ("factors", "all", "combos"):
        if args.stage == "combos" and _out("factors.json").exists():
            factor_report = json.loads(_out("factors.json").read_text(encoding="utf-8"))
        else:
            factor_report = run_factors(data, s)
    if args.stage in ("model", "all"):
        run_model(data, s)
    if args.stage in ("combos", "all"):
        run_combos(data, inp, s, factor_report)
    if args.stage in ("robust", "all"):
        run_robustness(data, inp, s)
    if args.stage in ("largecap", "all"):
        run_largecap(data, inp, s)
    if args.stage in ("capital", "all"):
        run_capital(data, inp, s)


if __name__ == "__main__":
    main()
