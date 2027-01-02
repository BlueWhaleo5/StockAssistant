"""P2: yếu tố cơ bản theo thời gian (báo cáo quý có ngày công bố + vốn hoá theo ngày), xem RESEARCH_PLAN mục P2.

Đúng thời điểm: yếu tố ngày t chỉ dùng báo cáo có ngày công bố < t. Lợi nhuận/doanh thu 4 quý chỉ tính khi đủ
4 quý liên tiếp. Báo cáo gần nhất cũ hơn STALE_DAYS ngày (mã ngừng báo cáo) thì coi như không có.

Bước A: phân tích từng yếu tố. Bước B: model_10 thêm 9 yếu tố so với cũ, cùng 10 nhóm seed, so theo cặp, đo cả
lợi nhuận danh mục và chất lượng đuôi trên (top 20%).

python -m src.research.fundamental_factors [--groups 10]
Đầu ra: reports/research/p2_fundamentals.json
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from src.config import get_path, get_settings
from src.data.flows import flows_dir
from src.data.fundamentals import fund_dir
from src.features.build import FEATURES
from src.research import tracking
from src.research.analysis import analyze_factor
from src.research.distribution import REFERENCE, paired, score_groups, simulate_all, top_tail
from src.research.factors import FACTOR_NAMES, Factor
from src.research.run import IS_END, _write
from src.research.survivorship import load_variant
from src.utils.logging import get_logger

log = get_logger(__name__)
H = 10
STALE_DAYS = 200
FUND_FACTORS = {
    "ep": Factor("Định giá", "Lợi nhuận 4 quý / vốn hoá", +1),
    "bp": Factor("Định giá", "Vốn chủ sở hữu / vốn hoá", +1),
    "roe": Factor("Chất lượng", "Lợi nhuận 4 quý / vốn chủ sở hữu bình quân", +1),
    "roa": Factor("Chất lượng", "Lợi nhuận 4 quý / tổng tài sản", +1),
    "gpa": Factor("Chất lượng", "Lợi nhuận gộp 4 quý / tổng tài sản", +1),
    "ni_yoy_eq": Factor("Tăng trưởng", "(LN quý − cùng kỳ) / vốn chủ sở hữu", +1),
    "sue": Factor("Tăng trưởng", "(LN quý − cùng kỳ) / độ lệch chuẩn 8 quý trước", +1),
    "rev_growth": Factor("Tăng trưởng", "Doanh thu 4 quý / 4 quý trước − 1", +1),
    "leverage": Factor("Rủi ro", "Tổng tài sản / vốn chủ sở hữu", -1),
}
FUND_NAMES = list(FUND_FACTORS)


def _div(a, b):
    return (a / b.where(b > 0)).replace([np.inf, -np.inf], np.nan)


def quarterly_metrics(fund: pd.DataFrame) -> pd.DataFrame:
    """Chỉ số theo từng quý báo cáo, kèm ngày bắt đầu được dùng (avail = ngày công bố + 1)."""
    f = fund.sort_values(["year", "quarter"]).copy()
    period = pd.PeriodIndex.from_fields(year=f["year"], quarter=f["quarter"], freq="Q")
    f.index = period
    f = f[~f.index.duplicated(keep="last")]
    f = f.reindex(pd.period_range(f.index.min(), f.index.max(), freq="Q"))   # quý thiếu → NaN, TTM không tính qua lỗ hổng
    rev = f["revenue"].where(f["revenue"] > 0)
    gp = f["gross_profit"].where(f["revenue"] > 0)
    ttm = lambda s: s.rolling(4, min_periods=4).sum()  # noqa: E731
    ni_ttm, rev_ttm, gp_ttm = ttm(f["ni"]), ttm(rev), ttm(gp)
    eq = f["equity"].where(f["equity"] > 0)
    yoy = f["ni"] - f["ni"].shift(4)
    out = pd.DataFrame({
        "avail": f["public_date"].cummax() + pd.Timedelta(days=1), "ni_ttm": ni_ttm, "equity": eq,
        "roe": _div(ni_ttm, (eq + eq.shift(4)) / 2), "roa": _div(ni_ttm, f["assets"]),
        "gpa": _div(gp_ttm, f["assets"]), "ni_yoy_eq": _div(yoy, eq),
        "sue": _div(yoy, yoy.shift(1).rolling(8, min_periods=4).std()),
        "rev_growth": _div(rev_ttm, rev_ttm.shift(4)) - 1, "leverage": _div(f["assets"], eq),
    })
    return out.dropna(subset=["avail"]).sort_values("avail", kind="stable")


def symbol_fund_factors(dates: pd.Series, fund: pd.DataFrame, mcap: pd.DataFrame | None) -> pd.DataFrame:
    """Yếu tố cơ bản cho các ngày `dates` của một mã (báo cáo mới nhất có avail ≤ ngày đó)."""
    q = quarterly_metrics(fund)
    q["avail"] = q["avail"].astype("datetime64[ns]")
    d = pd.DataFrame({"date": pd.to_datetime(dates).astype("datetime64[ns]").sort_values().values})
    out = pd.merge_asof(d, q, left_on="date", right_on="avail", direction="backward")
    stale = (out["date"] - out["avail"]).dt.days > STALE_DAYS
    out.loc[stale, [c for c in q.columns if c != "avail"]] = np.nan
    if mcap is not None:
        out = out.merge(mcap[["date", "mcap"]].drop_duplicates("date"), on="date", how="left")
        out["ep"] = _div(out["ni_ttm"], out["mcap"])
        out["bp"] = _div(out["equity"], out["mcap"])
    else:
        out["ep"] = out["bp"] = np.nan
    return out[["date", *FUND_NAMES]]


def compute_fund_factors(data: pd.DataFrame) -> pd.DataFrame:
    parts, missing = [], []
    for sym, g in data.groupby("symbol")["date"]:
        path = fund_dir() / f"{sym}.parquet"
        if not path.exists():
            missing.append(sym)
            continue
        fl = flows_dir() / f"{sym}.parquet"
        mcap = pd.read_parquet(fl, columns=["date", "mcap"]) if fl.exists() else None
        parts.append(symbol_fund_factors(g, pd.read_parquet(path), mcap).assign(symbol=sym))
    if missing:
        log.warning("%d mã chưa có báo cáo tài chính: %s", len(missing), ", ".join(missing[:20]))
    return pd.concat(parts, ignore_index=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="P2: yếu tố cơ bản")
    parser.add_argument("--groups", type=int, default=10)
    args = parser.parse_args()
    s = get_settings()
    data, prices, index_df, overlay = load_variant("full", s)
    n = len(data)
    data = data.merge(compute_fund_factors(data), on=["date", "symbol"], how="left")
    assert len(data) == n, "ghép yếu tố cơ bản làm đổi số dòng"
    coverage = {f: float(data[f].notna().mean()) for f in FUND_NAMES}

    costs = s["costs"]
    rt = 2 * costs["fee_per_side"] + costs["sell_tax"]
    periods = {"in_sample": (data["date"].min(), IS_END),
               "out_of_sample": (IS_END, data["date"].max() + pd.Timedelta(days=1))}
    step_a = {f: analyze_factor(data, f, [H], rt, periods) for f in FUND_NAMES}

    calendar = pd.DatetimeIndex(index_df["date"])
    proc = get_path("processed")
    base = score_groups(data, FEATURES + FACTOR_NAMES, args.groups, s, proc / "dist_scores_full.parquet")
    new = score_groups(data, FEATURES + FACTOR_NAMES + FUND_NAMES, args.groups, s,
                       proc / "dist_scores_full_p2.parquet")
    res = pd.concat([simulate_all(data, base, prices, calendar, overlay, s).assign(model="cũ"),
                     simulate_all(data, new, prices, calendar, overlay, s).assign(model="thêm P2")])
    ref = res[res["config"] == REFERENCE]
    ret = paired(ref, "thêm P2", "cũ", col="model")
    ic = paired(ref, "thêm P2", "cũ", col="model", value="ic")
    tt = pd.concat([top_tail(data, base).assign(model="cũ"), top_tail(data, new).assign(model="thêm P2")])
    tt_all = tt[tt["year"] == "all"]
    tail = paired(tt_all.rename(columns={"top_excess": "total_return"}), "thêm P2", "cũ", col="model")
    yearly = tt[tt["year"] != "all"].groupby(["year", "model"])["top_excess"].median().unstack()
    years_up = int((yearly["thêm P2"] > yearly["cũ"]).sum())
    criteria = {"return_up_7_of_10": bool(ret["a_wins"] >= 7 and ret["median_diff"] > 0),
                "top20_up_7_of_10": bool(tail["a_wins"] >= 7),
                "top20_up_4_of_6_years": bool(years_up >= 4)}
    report = {"coverage": coverage, "step_a": step_a,
              "step_b": {"return_paired": ret, "ic_paired": ic, "top20_paired": tail,
                         "top20_yearly": yearly.to_dict("index"), "years_up": years_up,
                         "configs": {c: paired(res[res["config"] == c], "thêm P2", "cũ", col="model")
                                     for c in res["config"].unique()},
                         "medians": res.groupby(["model", "config"])[["total_return", "max_drawdown", "sharpe", "ic"]]
                         .median().reset_index().to_dict("records")},
              "criteria": criteria, "passed": all(criteria.values())}
    _write("p2_fundamentals.json", report)
    tracking.log_report("p2_fundamentals", report, params={"groups": args.groups, "variant": "full"})
    _print(report)


def _print(r: dict) -> None:
    print(f"\nP2 – bước A, khoảng giữ {H} phiên (độ phủ = tỉ lệ dòng có giá trị)")
    print(f"{'yếu tố':<12}{'kỳ vọng':>8}{'phủ':>6}{'IC trong':>10}{'t':>6}{'IC ngoài':>10}{'t':>6}{'ròng/năm':>10}{'top−TB':>9}")
    for f in FUND_NAMES:
        a, b = r["step_a"][f]["in_sample"][str(H)], r["step_a"][f]["out_of_sample"][str(H)]
        top = b["quantile_excess"].get("5", float("nan"))
        print(f"{f:<12}{FUND_FACTORS[f].sign:>+8d}{r['coverage'][f]:>6.0%}{a['ic_mean']:>10.3f}{a['t_stat']:>6.1f}"
              f"{b['ic_mean']:>10.3f}{b['t_stat']:>6.1f}{b['best_side_net_annual']:>10.1%}{top:>9.2%}")
    b = r["step_b"]
    print("\nP2 – bước B: model_10 thêm 9 yếu tố cơ bản so với cũ, 10 nhóm seed, so theo cặp")
    print(f"  RankIC: cao hơn ở {b['ic_paired']['a_wins']}/10, chênh trung vị {b['ic_paired']['median_diff']:+.4f}")
    t = b["top20_paired"]
    print(f"  Top 20% vượt TB mỗi 10 phiên: cao hơn ở {t['a_wins']}/10, chênh trung vị {t['median_diff']:+.3%}")
    print("  Top 20% theo năm (trung vị), cũ → mới: " + ", ".join(
        f"{y}: {v['cũ']:.2%}→{v['thêm P2']:.2%}" for y, v in b["top20_yearly"].items()))
    for c, p in b["configs"].items():
        print(f"  {c:<26} lợi nhuận chênh trung vị {p['median_diff']:+.0%} (p10 {p['p10_diff']:+.0%}, "
              f"p90 {p['p90_diff']:+.0%}), thắng {p['a_wins']}/{p['groups']}, p = {p['sign_test_p']:.2f}")
    print("Tiêu chí: " + "; ".join(f"{k}: {'ĐẠT' if v else 'không'}" for k, v in r["criteria"].items())
          + f" → {'ĐẠT, đưa vào tiền ảo song song' if r['passed'] else 'KHÔNG ĐẠT'}")


if __name__ == "__main__":
    main()
