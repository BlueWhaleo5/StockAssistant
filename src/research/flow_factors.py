"""P1: yếu tố dòng tiền khối ngoại và số liệu phiên (VCI IQ), xem docs/RESEARCH_PLAN.md mục P1.

Bước A: phân tích từng yếu tố (kiểu R1) trên tập "full" của P3, dữ liệu đến 30/10/2026.
Bước B: model_10 với 39 đầu vào cũ so với 39 + 11 yếu tố dòng tiền, cùng 10 nhóm seed, so theo cặp.
Tiêu chí đạt được ghi trước trong RESEARCH_PLAN.md; module chỉ đo và báo đạt/không đạt.

Yếu tố tính trên các phiên có giao dịch của từng mã (cửa sổ N = N phiên có giao dịch), chỉ dùng số liệu đến
hết ngày t (số liệu khối ngoại công bố sau đóng cửa; lệnh mua ở giá mở cửa t+1).

python -m src.research.flow_factors [--groups 10]
Đầu ra: reports/research/p1_flows.json
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from src.config import get_path, get_settings
from src.data.flows import flows_dir
from src.features.build import FEATURES
from src.research import tracking
from src.research.analysis import analyze_factor, daily_rank_ic
from src.research.distribution import REFERENCE, paired, score_groups, simulate_all
from src.research.factors import FACTOR_NAMES, Factor
from src.research.run import IS_END, _write
from src.research.survivorship import load_variant
from src.utils.logging import get_logger

log = get_logger(__name__)
H = 10
FLOW_FACTORS = {
    "fnet_5": Factor("Khối ngoại", "Mua ròng 5 phiên / giá trị giao dịch 5 phiên", +1),
    "fnet_20": Factor("Khối ngoại", "Mua ròng 20 phiên / giá trị giao dịch 20 phiên", +1),
    "fnet_mcap_20": Factor("Khối ngoại", "Mua ròng 20 phiên / vốn hoá", +1),
    "fown_chg_20": Factor("Khối ngoại", "Thay đổi tỉ lệ sở hữu 20 phiên", +1),
    "froom_used": Factor("Khối ngoại", "Tỉ lệ room đã dùng", -1),
    "fpart_20": Factor("Khối ngoại", "(Mua + bán) / (2 × giá trị giao dịch), 20 phiên", +1),
    "deal_share_20": Factor("Giao dịch", "Giá trị thoả thuận / giá trị giao dịch, 20 phiên", -1),
    "order_imb_5": Factor("Lệnh đặt", "(Đặt mua − đặt bán) / tổng, TB 5 phiên", -1),
    "unmatched_imb": Factor("Lệnh đặt", "(Dư mua − dư bán) / tổng cuối phiên", +1),
    "size": Factor("Quy mô", "Âm log vốn hoá", +1),
    "turnover_20": Factor("Quy mô", "Giá trị giao dịch 20 phiên / vốn hoá", -1),
}
FLOW_NAMES = list(FLOW_FACTORS)


def _ratio(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a / b.where(b > 0)).replace([np.inf, -np.inf], np.nan)


def symbol_flow_factors(price: pd.DataFrame, flow: pd.DataFrame) -> pd.DataFrame:
    """price: các phiên có giao dịch (date, volume...); flow: số liệu VCI IQ. Trả về date + FLOW_NAMES."""
    days = price.loc[price["volume"] > 0, ["date"]].sort_values("date")
    f = days.merge(flow.drop_duplicates("date"), on="date", how="left")
    net = f["f_buy"] - f["f_sell"]
    out = pd.DataFrame({"date": f["date"]})
    for n in (5, 20):
        out[f"fnet_{n}"] = _ratio(net.rolling(n).sum(), f["value"].rolling(n).sum())
    out["fnet_mcap_20"] = _ratio(net.rolling(20).sum(), f["mcap"])
    out["fown_chg_20"] = f["f_own_pct"].diff(20)
    out["froom_used"] = 1 - _ratio(f["f_room"], f["f_room_total"])
    out["fpart_20"] = _ratio((f["f_buy"] + f["f_sell"]).rolling(20).sum(), 2 * f["value"].rolling(20).sum())
    out["deal_share_20"] = _ratio(f["deal_value"].rolling(20).sum(), f["value"].rolling(20).sum())
    out["order_imb_5"] = _ratio(f["buy_orders"] - f["sell_orders"], f["buy_orders"] + f["sell_orders"]).rolling(5).mean()
    out["unmatched_imb"] = _ratio(f["buy_unmatched"] - f["sell_unmatched"], f["buy_unmatched"] + f["sell_unmatched"])
    out["size"] = -np.log(f["mcap"].where(f["mcap"] > 0))
    out["turnover_20"] = _ratio(f["value"].rolling(20).sum(), f["mcap"])
    return out


def compute_flow_factors(prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    parts, missing = [], []
    for sym, price in prices.items():
        path = flows_dir() / f"{sym}.parquet"
        if not path.exists():
            missing.append(sym)
            continue
        parts.append(symbol_flow_factors(price, pd.read_parquet(path)).assign(symbol=sym))
    if missing:
        log.warning("%d mã chưa có dữ liệu dòng tiền: %s", len(missing), ", ".join(missing[:20]))
    return pd.concat(parts, ignore_index=True)


def yearly_ic(data: pd.DataFrame, score: pd.Series) -> pd.Series:
    d = data.loc[data["date"] >= IS_END, ["date", f"fwd_ret_{H}"]].assign(score=score).dropna()
    ic = daily_rank_ic(d, "score", f"fwd_ret_{H}")
    return ic.groupby(ic.index.year).mean()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="P1: yếu tố dòng tiền khối ngoại")
    parser.add_argument("--groups", type=int, default=10)
    args = parser.parse_args()
    s = get_settings()
    data, prices, index_df, overlay = load_variant("full", s)
    n = len(data)
    data = data.merge(compute_flow_factors(prices), on=["date", "symbol"], how="left")
    assert len(data) == n, "ghép dòng tiền làm đổi số dòng"
    coverage = {f: float(data[f].notna().mean()) for f in FLOW_NAMES}

    # Bước A
    costs = s["costs"]
    rt = 2 * costs["fee_per_side"] + costs["sell_tax"]
    periods = {"in_sample": (data["date"].min(), IS_END), "out_of_sample": (IS_END, data["date"].max() + pd.Timedelta(days=1))}
    step_a = {f: analyze_factor(data, f, [H], rt, periods) for f in FLOW_NAMES}
    chosen = [f for f in FLOW_NAMES if abs(step_a[f]["in_sample"][str(H)]["t_stat"]) >= 2
              and step_a[f]["in_sample"][str(H)]["best_side_net"] > 0]

    # Bước B
    calendar = pd.DatetimeIndex(index_df["date"])
    proc = get_path("processed")
    base = score_groups(data, FEATURES + FACTOR_NAMES, args.groups, s, proc / "dist_scores_full.parquet")
    new = score_groups(data, FEATURES + FACTOR_NAMES + FLOW_NAMES, args.groups, s, proc / "dist_scores_full_p1.parquet")
    res = pd.concat([simulate_all(data, base, prices, calendar, overlay, s).assign(model="cũ"),
                     simulate_all(data, new, prices, calendar, overlay, s).assign(model="thêm P1")])
    ref = res[res["config"] == REFERENCE]
    ic_wide = ref.pivot_table(index="group", columns="model", values="ic")
    ic_diff = ic_wide["thêm P1"] - ic_wide["cũ"]
    ret = paired(ref, "thêm P1", "cũ", col="model")
    years_base = pd.DataFrame({g: yearly_ic(data, base[g]) for g in base.columns}).median(axis=1)
    years_new = pd.DataFrame({g: yearly_ic(data, new[g]) for g in new.columns}).median(axis=1)
    year_up = int((years_new > years_base).sum())
    criteria = {
        "ic_up_8_of_10": bool((ic_diff > 0).sum() >= 0.8 * len(ic_diff) and ic_diff.median() > 0),
        "return_up_7_of_10": bool(ret["a_wins"] >= 0.7 * ret["groups"] and ret["median_diff"] > 0),
        "ic_up_4_of_6_years": bool(year_up >= 4),
    }
    report = {
        "coverage": coverage, "step_a": step_a, "chosen_in_sample": chosen,
        "step_b": {"ic_old": ic_wide["cũ"].to_dict(), "ic_new": ic_wide["thêm P1"].to_dict(),
                   "ic_diff_median": float(ic_diff.median()), "ic_up_groups": int((ic_diff > 0).sum()),
                   "return_paired": ret, "yearly_ic_old": years_base.to_dict(), "yearly_ic_new": years_new.to_dict(),
                   "years_up": year_up,
                   "configs": {c: paired(res[res["config"] == c], "thêm P1", "cũ", col="model")
                               for c in res["config"].unique()}},
        "criteria": criteria, "passed": all(criteria.values()),
    }
    _write("p1_flows.json", report)
    tracking.log_report("p1_flows", report, params={"groups": args.groups, "variant": "full"})
    _print(report)


def _print(r: dict) -> None:
    print(f"\nP1 – bước A, khoảng giữ {H} phiên (độ phủ = tỉ lệ dòng có giá trị)")
    print(f"{'yếu tố':<15}{'kỳ vọng':>8}{'phủ':>6}{'IC trong':>10}{'t':>6}{'IC ngoài':>10}{'t':>6}{'ròng/năm':>10}")
    for f in FLOW_NAMES:
        a, b = r["step_a"][f]["in_sample"][str(H)], r["step_a"][f]["out_of_sample"][str(H)]
        print(f"{f:<15}{FLOW_FACTORS[f].sign:>+8d}{r['coverage'][f]:>6.0%}{a['ic_mean']:>10.3f}{a['t_stat']:>6.1f}"
              f"{b['ic_mean']:>10.3f}{b['t_stat']:>6.1f}{b['best_side_net_annual']:>10.1%}")
    print("Chọn trong mẫu: " + (", ".join(r["chosen_in_sample"]) or "không có"))
    b = r["step_b"]
    print(f"\nP1 – bước B: model_10 thêm 11 yếu tố so với cũ, {len(b['ic_old'])} nhóm seed")
    print(f"  RankIC: tăng ở {b['ic_up_groups']}/{len(b['ic_old'])} nhóm, chênh trung vị {b['ic_diff_median']:+.4f}")
    for c, p in b["configs"].items():
        print(f"  {c:<26} lợi nhuận chênh trung vị {p['median_diff']:+.0%} (p10 {p['p10_diff']:+.0%}, "
              f"p90 {p['p90_diff']:+.0%}), thắng {p['a_wins']}/{p['groups']}, p = {p['sign_test_p']:.2f}")
    print("  RankIC theo năm (trung vị các nhóm), cũ → mới: " + ", ".join(
        f"{y}: {b['yearly_ic_old'][y]:.3f}→{b['yearly_ic_new'][y]:.3f}" for y in b["yearly_ic_old"]))
    print("Tiêu chí: " + "; ".join(f"{k}: {'ĐẠT' if v else 'không'}" for k, v in r["criteria"].items())
          + f" → {'ĐẠT, đưa vào tiền ảo song song' if r['passed'] else 'KHÔNG ĐẠT'}")


if __name__ == "__main__":
    main()
