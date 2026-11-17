"""P7: ràng buộc ngành cho danh mục top k, xem docs/RESEARCH_PLAN.md mục P7.

Dùng 10 mô hình của công cụ phân phối (tập full, không train lại) và cấu hình tiền ảo; so theo cặp:
không ràng buộc / tối đa 2 mã mỗi ngành / tối đa 1 mã mỗi ngành (ICB cấp 2 của VCI).

python -m src.research.sectors      (cần trước: python -m src.research.distribution --variant full)
Đầu ra: reports/research/p7_sectors.json; bảng ngành lưu data/sectors.parquet
"""
from __future__ import annotations

import sys

import pandas as pd

from src.config import ROOT, get_path, get_settings
from src.data.sources import vci
from src.research import tracking
from src.research.distribution import CONFIGS, REFERENCE, paired, simulate_all
from src.research.run import IS_END, _write
from src.research.survivorship import load_variant
from src.utils.logging import get_logger
from src.utils.safety import is_valid_symbol

log = get_logger(__name__)
ICB2 = {"0500": "Dầu khí", "1300": "Hoá chất", "1700": "Tài nguyên cơ bản", "2300": "Xây dựng & vật liệu",
        "2700": "Hàng & dịch vụ công nghiệp", "3300": "Ô tô & phụ tùng", "3500": "Thực phẩm & đồ uống",
        "3700": "Hàng cá nhân & gia dụng", "4500": "Y tế", "5300": "Bán lẻ", "5500": "Truyền thông",
        "5700": "Du lịch & giải trí", "6500": "Viễn thông", "7500": "Tiện ích", "8300": "Ngân hàng",
        "8500": "Bảo hiểm", "8600": "Bất động sản", "8700": "Dịch vụ tài chính", "9500": "Công nghệ"}
CAPS = {"tối đa 2 mã/ngành": 2, "tối đa 1 mã/ngành": 1}


def sectors_file():
    return ROOT / "data" / "sectors.parquet"


def load_sectors(refresh: bool = False) -> dict[str, str]:
    """Mã → mã ngành ICB cấp 2 (chuỗi 4 chữ số), từ danh sách mã VCI (gồm cả mã đã huỷ niêm yết)."""
    path = sectors_file()
    if refresh or not path.exists():
        lst = vci.list_symbols()
        st = lst[(lst["type"] == "STOCK") & lst["symbol"].map(is_valid_symbol)][["symbol", "icbCode2"]].dropna()
        st = st.assign(icb2=st["icbCode2"].astype(str).str.zfill(4)).drop_duplicates("symbol")
        st[["symbol", "icb2"]].to_parquet(path, index=False)
    df = pd.read_parquet(path)
    return dict(zip(df["symbol"], df["icb2"]))


def concentration(data: pd.DataFrame, scores: pd.DataFrame, sectors: dict[str, str], k: int = 5) -> dict:
    """Mức tập trung ngành của top k theo điểm mỗi ngày (ngoài mẫu), trung vị qua các nhóm seed."""
    oos = data["date"] >= IS_END
    shares, top_sectors = [], []
    for g in scores.columns:
        d = data.loc[oos, ["date", "symbol"]].assign(score=scores.loc[oos, g]).dropna()
        top = d[d.groupby("date")["score"].rank(ascending=False, method="first") <= k]
        top = top.assign(sector=top["symbol"].map(sectors))
        most = top.groupby(["date", "sector"]).size().groupby("date").max()
        shares.append(float((most >= 3).mean()))
        top_sectors.append(top["sector"].value_counts(normalize=True))
    mix = pd.concat(top_sectors, axis=1).median(axis=1).sort_values(ascending=False)
    return {"days_with_3plus_same_sector": float(pd.Series(shares).median()),
            "sector_mix_top": {f"{s} {ICB2.get(s, '?')}": float(v) for s, v in mix.head(6).items()}}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    s = get_settings()
    data, prices, index_df, overlay = load_variant("full", s)
    cache = get_path("processed") / "dist_scores_full.parquet"
    if not cache.exists():
        sys.exit("Chưa có điểm của 10 nhóm seed. Chạy trước: python -m src.research.distribution --variant full")
    scores = pd.read_parquet(cache).set_index(data.index)
    sectors = load_sectors()
    covered = data["symbol"].drop_duplicates().map(sectors).notna().mean()
    k, r, b, o = CONFIGS[REFERENCE]
    configs = {REFERENCE: (k, r, b, o), **{name: (k, r, b, o, {"sectors": sectors, "max_per_sector": cap})
                                           for name, cap in CAPS.items()}}
    res = simulate_all(data, scores, prices, pd.DatetimeIndex(index_df["date"]), overlay, s, configs)
    report = {"coverage": float(covered), "concentration": concentration(data, scores, sectors, k), "variants": {}}
    for name in CAPS:
        ret = paired(res, name, REFERENCE)
        dd = paired(res, name, REFERENCE, value="max_drawdown")
        sh = paired(res, name, REFERENCE, value="sharpe")
        dd_wide = res.pivot_table(index="group", columns="config", values="max_drawdown")
        dd_lower = int(dd["groups"] - dd["a_wins"] - (dd_wide[name] == dd_wide[REFERENCE]).sum())
        criteria = {"maxdd_lower_7_of_10": dd_lower >= 7, "sharpe_higher_7_of_10": sh["a_wins"] >= 7,
                    "return_not_below_minus_10pp": ret["median_diff"] >= -0.10}
        report["variants"][name] = {"return": ret, "max_drawdown": dd, "maxdd_lower_groups": dd_lower, "sharpe": sh,
                                    "criteria": {c: bool(v) for c, v in criteria.items()},
                                    "passed": bool(all(criteria.values()))}
    med = res.groupby("config")[["total_return", "max_drawdown", "sharpe", "trade_mean", "trade_win", "turnover"]].median()
    report["medians"] = med.to_dict("index")
    _write("p7_sectors.json", report)
    tracking.log_report("p7_sectors", report, params={"variant": "full", "caps": CAPS})
    _print(report)


def _print(r: dict) -> None:
    c = r["concentration"]
    print(f"\nP7 – ràng buộc ngành. Có ngành cho {r['coverage']:.0%} số mã.")
    print(f"Không ràng buộc, top 5 theo điểm: {c['days_with_3plus_same_sector']:.0%} số ngày có ≥ 3 mã cùng ngành; "
          "tỉ trọng ngành: " + ", ".join(f"{k} {v:.0%}" for k, v in c["sector_mix_top"].items()))
    print(f"\n{'cấu hình':<22}{'lợi nhuận':>10}{'MaxDD':>8}{'Sharpe':>8}{'lãi/lệnh':>10}{'thắng':>7}{'quay vòng':>10}  (trung vị 10 nhóm)")
    for name, m in r["medians"].items():
        print(f"{name:<22}{m['total_return']:>10.0%}{m['max_drawdown']:>8.0%}{m['sharpe']:>8.2f}{m['trade_mean']:>10.2%}"
              f"{m['trade_win']:>7.0%}{m['turnover']:>10.1f}")
    for name, v in r["variants"].items():
        print(f"\n{name} so với không ràng buộc (cùng nhóm seed):")
        print(f"  lợi nhuận chênh trung vị {v['return']['median_diff']:+.0%}, cao hơn ở {v['return']['a_wins']}/10")
        print(f"  MaxDD thấp hơn ở {v['maxdd_lower_groups']}/10 (chênh trung vị {v['max_drawdown']['median_diff']:+.1%})")
        print(f"  Sharpe cao hơn ở {v['sharpe']['a_wins']}/10 (chênh trung vị {v['sharpe']['median_diff']:+.2f})")
        print("  Tiêu chí: " + "; ".join(f"{k}: {'ĐẠT' if x else 'không'}" for k, x in v["criteria"].items())
              + f" → {'ĐẠT' if v['passed'] else 'KHÔNG ĐẠT'}")


if __name__ == "__main__":
    main()
