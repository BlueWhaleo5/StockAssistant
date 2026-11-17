"""P2b: đưa yếu tố cơ bản vào mô hình bằng thứ hạng trong ngày, xem docs/RESEARCH_PLAN.md mục P2b.

Hai lần thử, so theo cặp với model_10 cũ trên cùng 10 nhóm seed:
1. "xếp hạng": 39 đầu vào cũ + 9 yếu tố cơ bản dạng thứ hạng phần trăm trong ngày, train lại;
2. "kết hợp": hạng(điểm cũ) + BLEND_W × hạng(ep), không train; thiếu ep thì hạng trung tính 0,5.

python -m src.research.p2b [--groups 10]
Đầu ra: reports/research/p2b.json
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from src.config import get_path, get_settings
from src.features.build import FEATURES
from src.research import tracking
from src.research.distribution import REFERENCE, paired, score_groups, simulate_all, top_tail
from src.research.factors import FACTOR_NAMES
from src.research.fundamental_factors import FUND_NAMES, compute_fund_factors
from src.research.run import _write
from src.research.survivorship import load_variant
from src.utils.logging import get_logger

log = get_logger(__name__)
BLEND_W = 0.5
RANKED = [f"{f}_rank" for f in FUND_NAMES]


def daily_rank(data: pd.DataFrame, col: str) -> pd.Series:
    return data.groupby("date")[col].rank(pct=True)


def blend(data: pd.DataFrame, scores: pd.DataFrame, factor: str = "ep", w: float = BLEND_W) -> pd.DataFrame:
    """Hạng trong ngày của điểm mô hình + w × hạng trong ngày của yếu tố (thiếu → 0,5); giữ NaN nếu thiếu điểm."""
    fr = daily_rank(data, factor).fillna(0.5)
    out = pd.DataFrame(index=scores.index)
    for g in scores.columns:
        r = scores[g].groupby(data["date"]).rank(pct=True)
        out[g] = r + w * fr.where(r.notna())
    return out


def compare(data, base, new, name, prices, calendar, overlay, s) -> dict:
    res = pd.concat([simulate_all(data, base, prices, calendar, overlay, s).assign(model="cũ"),
                     simulate_all(data, new, prices, calendar, overlay, s).assign(model=name)])
    ref = res[res["config"] == REFERENCE]
    ret = paired(ref, name, "cũ", col="model")
    ic = paired(ref, name, "cũ", col="model", value="ic")
    tt = pd.concat([top_tail(data, base).assign(model="cũ"), top_tail(data, new).assign(model=name)])
    tail = paired(tt[tt["year"] == "all"].rename(columns={"top_excess": "total_return"}), name, "cũ", col="model")
    yearly = tt[tt["year"] != "all"].groupby(["year", "model"])["top_excess"].median().unstack()
    years_up = int((yearly[name] > yearly["cũ"]).sum())
    criteria = {"return_up_7_of_10": bool(ret["a_wins"] >= 7 and ret["median_diff"] > 0),
                "top20_up_7_of_10": bool(tail["a_wins"] >= 7), "top20_up_4_of_6_years": bool(years_up >= 4)}
    med = res.groupby(["model", "config"])[["total_return", "max_drawdown", "sharpe"]].median()
    return {"return_paired": ret, "ic_paired": ic, "top20_paired": tail, "top20_yearly": yearly.to_dict("index"),
            "years_up": years_up, "configs": {c: paired(res[res["config"] == c], name, "cũ", col="model")
                                              for c in res["config"].unique()},
            "medians": med.reset_index().to_dict("records"), "criteria": criteria, "passed": all(criteria.values())}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="P2b: yếu tố cơ bản dạng thứ hạng")
    parser.add_argument("--groups", type=int, default=10)
    args = parser.parse_args()
    s = get_settings()
    data, prices, index_df, overlay = load_variant("full", s)
    n = len(data)
    data = data.merge(compute_fund_factors(data), on=["date", "symbol"], how="left")
    assert len(data) == n
    for f, r in zip(FUND_NAMES, RANKED):
        data[r] = daily_rank(data, f)
    calendar = pd.DatetimeIndex(index_df["date"])
    proc = get_path("processed")
    base = score_groups(data, FEATURES + FACTOR_NAMES, args.groups, s, proc / "dist_scores_full.parquet")
    report = {"blend_weight": BLEND_W, "variants": {}}
    blended = blend(data, base)
    report["variants"]["kết hợp"] = compare(data, base, blended, "kết hợp", prices, calendar, overlay, s)
    ranked = score_groups(data, FEATURES + FACTOR_NAMES + RANKED, args.groups, s, proc / "dist_scores_full_p2b.parquet")
    report["variants"]["xếp hạng"] = compare(data, base, ranked, "xếp hạng", prices, calendar, overlay, s)
    _write("p2b.json", report)
    tracking.log_report("p2b_fundamentals_ranked", report, params={"groups": args.groups, "blend_weight": BLEND_W})
    _print(report)


def _print(r: dict) -> None:
    for name, v in r["variants"].items():
        print(f"\nP2b – {name} so với model_10 cũ (10 nhóm seed, so theo cặp)")
        print(f"  RankIC: cao hơn ở {v['ic_paired']['a_wins']}/10, chênh trung vị {v['ic_paired']['median_diff']:+.4f}")
        t = v["top20_paired"]
        print(f"  Top 20% vượt TB mỗi 10 phiên: cao hơn ở {t['a_wins']}/10, chênh trung vị {t['median_diff']:+.3%}")
        print("  Top 20% theo năm (trung vị), cũ → mới: " + ", ".join(
            f"{y}: {x['cũ']:.2%}→{x[name]:.2%}" for y, x in v["top20_yearly"].items()))
        for c, p in v["configs"].items():
            print(f"  {c:<26} lợi nhuận chênh trung vị {p['median_diff']:+.0%} (p10 {p['p10_diff']:+.0%}, "
                  f"p90 {p['p90_diff']:+.0%}), thắng {p['a_wins']}/{p['groups']}, p = {p['sign_test_p']:.2f}")
        print("  Tiêu chí: " + "; ".join(f"{k}: {'ĐẠT' if x else 'không'}" for k, x in v["criteria"].items())
              + f" → {'ĐẠT' if v['passed'] else 'KHÔNG ĐẠT'}")


if __name__ == "__main__":
    main()
