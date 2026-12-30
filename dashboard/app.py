"""Giai đoạn 4: dashboard Streamlit.

Chạy: streamlit run dashboard/app.py
Chỉ đọc dữ liệu (data/stock.db, data/processed, reports); không đặt lệnh, không tải dữ liệu.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import get_path, get_settings  # noqa: E402

SERIES = {"model_10": "#2a78d6", "etf": "#eb6834"}     # màu theo danh mục, cố định
MUTED, GRID = "#8a8986", "rgba(128,128,128,0.18)"

st.set_page_config(page_title="StockAssistant", layout="wide")
s = get_settings()


@st.cache_data(ttl=300)
def query(sql: str) -> pd.DataFrame:
    path = get_path("database")
    if not path.exists():
        return pd.DataFrame()
    with sqlite3.connect(path) as conn:
        try:
            return pd.read_sql(sql, conn)
        except Exception:  # bảng chưa có
            return pd.DataFrame()


@st.cache_data(ttl=300)
def read_parquet(path: str, columns: list[str] | None = None) -> pd.DataFrame:
    p = Path(path)
    return pd.read_parquet(p, columns=columns) if p.exists() else pd.DataFrame()


def read_json(name: str) -> dict | None:
    p = get_path("reports") / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def style(fig: go.Figure, y_title: str, pct: bool = False) -> go.Figure:
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified",
                      legend=dict(orientation="h", y=1.08, x=0), plot_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(title=y_title, gridcolor=GRID, zeroline=False, tickformat=".0%" if pct else ",.0f")
    return fig


def vnd(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") + " đ"


st.title("StockAssistant")
st.caption("Công cụ nghiên cứu cá nhân, không phải khuyến nghị đầu tư.")
tab_paper, tab_market, tab_scan, tab_research, tab_runs = st.tabs(
    ["Tiền ảo", "Thị trường", "Bộ lọc", "Nghiên cứu", "Nhật ký chạy"])

# ---------------------------------------------------------------- tiền ảo
with tab_paper:
    eq = query("SELECT * FROM paper_equity ORDER BY date")
    state = query("SELECT * FROM paper_state")
    if eq.empty:
        st.info("Chưa có danh mục ảo. Chạy: `python -m src.paper.live init`")
    else:
        eq["date"] = pd.to_datetime(eq["date"])
        books = {r.portfolio: json.loads(r.state_json) for r in state.itertuples()}
        cols = st.columns(len(books) + 1)
        for col, (name, b) in zip(cols, books.items()):
            value = eq[eq["portfolio"] == name]["equity"].iloc[-1]
            col.metric(name, vnd(value), f"{value / b['capital'] - 1:+.2%} từ {eq['date'].min():%d/%m/%Y}")
        last = eq[eq["date"] == eq["date"].max()]
        main = last[last["portfolio"] == "model_10"]
        if not main.empty:
            cols[-1].metric("Lớp rủi ro (VN30 > MA200)", "Trong thị trường" if main["in_market"].iloc[0] else "Đứng ngoài")

        st.subheader("Giá trị danh mục")
        fig = go.Figure()
        for name, g in eq.groupby("portfolio"):
            fig.add_scatter(x=g["date"], y=g["equity"] / g["equity"].iloc[0] - 1, name=name, mode="lines+markers",
                            line=dict(width=2, color=SERIES.get(name, MUTED)), marker=dict(size=8),
                            hovertemplate="%{y:+.2%}")
        st.plotly_chart(style(fig, "Lãi/lỗ từ đầu", pct=True), width="stretch")
        with st.expander("Bảng số liệu"):
            st.dataframe(eq.pivot(index="date", columns="portfolio", values="equity").sort_index(ascending=False),
                         width="stretch")

        left, right = st.columns(2)
        with left:
            st.subheader("Đang giữ")
            rows = [{"Danh mục": n, "Mã": sym, "Số cp": p["shares"], "Ngày mua": p["entry_date"],
                     "Giá gần nhất": p["last_price"], "Lãi/lỗ": p["last_price"] * p["shares"] * 1000 / p["cost"] - 1}
                    for n, b in books.items() for sym, p in b["positions"].items()]
            if rows:
                st.dataframe(pd.DataFrame(rows).style.format({"Lãi/lỗ": "{:+.1%}", "Giá gần nhất": "{:.2f}"}),
                             width="stretch", hide_index=True)
            else:
                st.write("Không giữ mã nào.")
        with right:
            st.subheader("Lệnh cho phiên sau")
            for n, b in books.items():
                if b["to_sell"]:
                    st.write(f"**{n}** bán: {', '.join(b['to_sell'])}")
                if b["to_buy"]:
                    slots = b["k"] - len(set(b["positions"]) - set(b["to_sell"]))
                    st.write(f"**{n}** mua tối đa {slots} mã theo thứ tự: {', '.join(b['to_buy'][:slots + 3])}")
                if not b["to_sell"] and not b["to_buy"]:
                    st.write(f"**{n}**: không có lệnh.")

        st.subheader("Lịch sử khớp lệnh")
        fills = query("SELECT date, portfolio, side, symbol, shares, price, value, fees, net_return FROM paper_fills ORDER BY id DESC")
        if fills.empty:
            st.write("Chưa có lệnh nào khớp.")
        else:
            fills["side"] = fills["side"].map({"buy": "Mua", "sell": "Bán"})
            st.dataframe(fills.style.format({"value": "{:,.0f}", "fees": "{:,.0f}", "price": "{:.2f}",
                                             "net_return": lambda v: "" if pd.isna(v) else f"{v:+.1%}"}),
                         width="stretch", hide_index=True)

        st.subheader("Mô hình trên dữ liệu thật")
        pred = query("SELECT trade_date, symbol, probability, signal, actual_return FROM predictions WHERE model_version NOT GLOB 'replay_*'")
        done = pred.dropna(subset=["actual_return"])
        if done.empty:
            st.write(f"Chưa có dự đoán nào đủ {s['paper']['model_horizon']} phiên để đối chiếu. "
                     "RankIC thực tế sẽ xuất hiện sau khoảng 2 tuần chạy.")
        else:
            ic = done.groupby("trade_date").apply(lambda g: g["probability"].rank().corr(g["actual_return"].rank()))
            c1, c2 = st.columns(2)
            c1.metric("RankIC thực tế trung bình", f"{ic.mean():.3f}", f"{len(ic)} phiên; kiểm chứng ngoài mẫu ≈ 0,04")
            c2.metric("Tỉ lệ phiên RankIC > 0", f"{(ic > 0).mean():.0%}")
            fig = go.Figure(go.Bar(x=pd.to_datetime(ic.index), y=ic.values, marker_color=SERIES["model_10"],
                                   hovertemplate="%{y:.3f}", name="RankIC"))
            st.plotly_chart(style(fig, "RankIC"), width="stretch")

# ---------------------------------------------------------------- thị trường
with tab_market:
    target = s["timing"]["target"]
    px = read_parquet(str(get_path("raw") / f"{target}.parquet"), ["date", "close"])
    if px.empty:
        st.info(f"Chưa có dữ liệu {target}.")
    else:
        px = px.sort_values("date").tail(500)
        px["ma200"] = px["close"].rolling(200).mean()
        above = px["close"].iloc[-1] > px["ma200"].iloc[-1]
        st.metric(f"{target} so với MA200", f"{px['close'].iloc[-1]:,.1f}",
                  f"{px['close'].iloc[-1] / px['ma200'].iloc[-1] - 1:+.1%} ({'trên' if above else 'dưới'} MA200)")
        fig = go.Figure()
        fig.add_scatter(x=px["date"], y=px["close"], name=target, line=dict(width=2, color=SERIES["model_10"]))
        fig.add_scatter(x=px["date"], y=px["ma200"], name="MA200", line=dict(width=2, color=MUTED, dash="dash"))
        st.plotly_chart(style(fig, "Điểm"), width="stretch")

    feats = read_parquet(str(get_path("processed") / "features.parquet"), ["date", "close_ma20"])
    if not feats.empty:
        breadth = feats.groupby("date")["close_ma20"].apply(lambda x: (x > 0).mean()).tail(250)
        st.subheader("Độ rộng thị trường: tỉ lệ mã trên MA20")
        fig = go.Figure(go.Scatter(x=breadth.index, y=breadth.values, name="Độ rộng", mode="lines",
                                   line=dict(width=2, color=SERIES["model_10"]), hovertemplate="%{y:.0%}"))
        fig.add_hline(y=0.5, line=dict(color=MUTED, dash="dot", width=1))
        st.plotly_chart(style(fig, "Tỉ lệ mã", pct=True), width="stretch")

    pred = query("SELECT trade_date, symbol, probability FROM predictions")
    if not pred.empty:
        day = pred["trade_date"].max()
        top = pred[pred["trade_date"] == day].sort_values("probability", ascending=False).head(15)
        st.subheader(f"Mô hình xếp hạng cao nhất, phiên {day}")
        st.dataframe(top.rename(columns={"symbol": "Mã", "probability": "Điểm"})[["Mã", "Điểm"]]
                     .assign(Hạng=range(1, len(top) + 1)).set_index("Hạng"), width="stretch")

# ---------------------------------------------------------------- bộ lọc
with tab_scan:
    feats = read_parquet(str(get_path("processed") / "features.parquet"))
    if feats.empty:
        st.info("Chưa có bảng đặc trưng. Chạy: `python -m src.features.build`")
    else:
        from src.data.universe import load as load_universe
        from src.screener.scan import explain, scan

        dates = sorted(feats["date"].unique())[::-1][:30]
        date = st.selectbox("Phiên", dates, format_func=lambda d: f"{pd.Timestamp(d):%d/%m/%Y}")
        uni = load_universe()
        statuses = uni.set_index("symbol")["status"] if uni is not None and date == dates[0] else None
        result = scan(feats, date, s, statuses)
        st.caption("Nghiên cứu cho thấy mua đuổi mã đột biến ở phiên sau thường lỗ. Bộ lọc chỉ để theo dõi và cảnh báo.")
        for group, title in {"warn": "Cảnh báo giảm", "watch": "Đột biến (theo dõi)", "buy": "Đột biến đạt điều kiện an toàn"}.items():
            rows = result[result["group"] == group]
            st.subheader(f"{title}: {len(rows)} mã")
            if not rows.empty:
                st.dataframe(pd.DataFrame({"Mã": rows["symbol"], "Giá": rows["close"].round(2),
                                           "Lý do": [explain(r, s) for _, r in rows.iterrows()]}),
                             width="stretch", hide_index=True)

# ---------------------------------------------------------------- nghiên cứu
with tab_research:
    relative_runs = sorted((get_path("reports") / "relative").glob("*/summary.json"), reverse=True)
    if relative_runs:
        st.subheader("Vượt VN30 và vốn theo lô · P35–P40")
        rel_file = st.selectbox("Bộ kết quả P35–P40", relative_runs, format_func=lambda p: p.parent.name)
        rel_root = rel_file.parent
        rel_info = json.loads(rel_file.read_text())
        st.caption(f"{rel_info['start']} đến {rel_info['end']} · {rel_info['sessions']} phiên · "
                   "Giá điều chỉnh, thanh khoản mô phỏng. Các cửa sổ 250 phiên chồng lấn.")
        rk = st.radio("Số mã tối đa P35–P40", [1, 5], horizontal=True)
        st.caption(f"Vốn {2*rk} triệu đồng. commit là P24, beat xếp hạng theo khả năng vượt VN30, "
                   "fit cân đối thứ hạng với tiền có thể mua lô chẵn. unit là mô phỏng mua từng cổ phiếu.")
        rel_tab = pd.read_csv(rel_root / "results.csv", index_col=0)
        rel_tab = rel_tab[rel_tab.index.str.endswith(f"_k{rk}")]
        rel_pct = ["total_return", "max_drawdown", "es95", "exposure", "excess"]
        st.dataframe(rel_tab[[*rel_pct, "sharpe", "beta"]].style.format(
            {**dict.fromkeys(rel_pct, "{:.2%}"), "sharpe": "{:.2f}", "beta": "{:.2f}"}))
        rel_plot = st.multiselect("Đường NAV P35–P40", [*rel_tab.index, "vn30", "vnindex"],
                                  default=[f"{n}_k{rk}" for n in ("commit", "beat", "fit")] + ["vn30"])
        if rel_plot:
            st.line_chart(pd.read_csv(rel_root / "nav.csv", index_col=0, parse_dates=True)[rel_plot])
        rel_views = {"Khởi tạo lại": "window_summary", "Vốn ban đầu": "capital", "Tăng trượt giá": "stress",
                     "Tác động từng mã": "attribution", "Khoảng tin cậy": "paired", "Chọn mô hình": "selection",
                     "Phơi nhiễm nhân tố": "exposures", "Kiểm soát rủi ro": "guard"}
        rel_view = st.selectbox("Chi tiết P35–P40", list(rel_views))
        rel_df = pd.read_csv(rel_root / (rel_views[rel_view] + ".csv"))
        if "k" in rel_df:
            rel_df = rel_df[rel_df.k == rk]
        elif "strategy" in rel_df:
            rel_df = rel_df[rel_df.strategy.isin(rel_tab.index)]
        elif "base" in rel_df:
            rel_df = rel_df[rel_df.base == ("ridge" if rk == 1 else "ensemble")]
        elif "model" in rel_df:
            rel_df = rel_df[rel_df.model.isin(rel_tab.signal)]
        st.dataframe(rel_df, hide_index=True)
        rel_seal = get_path("reports") / "independent" / "seal.json"
        if rel_seal.exists():
            rel_evidence = json.loads(rel_seal.read_text())["evidence"]
            st.caption(f"P40 · Khóa sau phiên {rel_evidence['end']}. Phiên kiểm tra {rel_evidence['books']} "
                       "sổ P28 cũ được tách khỏi đánh giá 16 sổ mới. Chỉ xét sau 60 phiên và 10 vị thế đã đóng mỗi sổ.")
    frontiers = sorted((get_path("reports") / "frontier").glob("*/summary.json"), reverse=True)
    if frontiers:
        st.subheader("Kỳ nắm giữ và chi phí · P29–P34")
        front_meta = st.selectbox("Bộ kết quả P29–P34", frontiers, format_func=lambda p: p.parent.name)
        front_root = front_meta.parent
        front_info = json.loads(front_meta.read_text())
        st.caption(f"{front_info['configs']} cấu hình · {front_info['executions']} lượt theo chi phí · "
                   f"{front_info['restarts']} lượt khởi tạo lại · giá điều chỉnh và thanh khoản mô phỏng")
        fk = st.radio("Số mã tối đa P29–P34", [1, 5], horizontal=True)
        front_table = pd.read_csv(front_root / "results.csv").set_index("strategy")
        front_table = front_table[front_table.index.str.endswith(f"_k{fk}")]
        origin = st.radio("Ngày khởi tạo bằng tiền mặt", sorted(front_table.start.unique()), horizontal=True)
        front_table = front_table[front_table.start == origin]
        st.caption("commit là P24. cost chỉ đổi mã khi mức lợi nhuận tăng thêm ước tính đủ bù chi phí, "
                   "với ngoại lệ cho mã rơi khỏi nhóm 6k." if origin == front_info["start"] else
                   "matched là P24 cùng ngày khởi tạo. eligible giới hạn nhóm ứng viên P31. "
                   "meta áp dụng thêm ngưỡng xác suất 50%.")
        st.dataframe(front_table[["total_return", "sharpe", "max_drawdown", "n_trades", "median_hold",
                                  "cost_rate"]].style.format({"total_return": "{:.2%}", "sharpe": "{:.2f}",
                                                            "max_drawdown": "{:.2%}", "cost_rate": "{:.2%}"}))
        curves_front = pd.read_csv(front_root / "nav.csv", index_col=0, parse_dates=True)
        plot_front = st.multiselect("NAV theo chiến lược", list(front_table.index),
                                    default=([f"{n}_k{fk}" for n in ("commit", "fixed20", "cost")]
                                             if origin == front_info["start"] else list(front_table.index)))
        if plot_front:
            st.line_chart(curves_front[plot_front].dropna())
        tables_front = {"Chi phí mỗi chiều": "stress", "Theo năm": "annual", "Kiểm định chênh lệch": "paired",
                        "Rủi ro Monte Carlo": "monte_carlo", "Tín hiệu giá": "factor_tests",
                        "Lọc lệnh 20 phiên": "meta", "Trạng thái VN30": "regimes",
                        "Khởi tạo lại 250 phiên": "restart_summary"}
        view_front = st.selectbox("Chi tiết P29–P34", list(tables_front))
        table_front = tables_front[view_front]
        df_front = pd.read_csv(front_root / (table_front + ".csv"))
        if table_front == "restart_summary":
            st.caption("Khởi tạo lại bằng tiền mặt theo lịch cố định, dùng chung cho cả hai ngày khởi tạo ở trên.")
            df_front = df_front[df_front.strategy.str.endswith(f"_k{fk}")]
        elif table_front == "meta":
            df_front = df_front[df_front.model.isin(["ridge", "expanded"] if fk == 1 else ["ensemble", "expanded_mix"])]
        elif table_front not in ("factor_tests", "regimes"):
            df_front = df_front[df_front.strategy.isin(front_table.index)]
        if table_front == "monte_carlo":
            st.caption("Tái lấy mẫu 250 phiên từ lịch sử. Tần suất lỗ mô phỏng không dự báo xác suất lỗ thực tế.")
        st.dataframe(df_front)
    experiments = sorted((get_path("reports") / "trials").glob("*/summary.json"), reverse=True)
    if experiments:
        st.subheader("Khớp lệnh và hiệu chỉnh xác suất · P23–P28")
        trial_meta = st.selectbox("Đợt thử nghiệm", experiments, format_func=lambda p: p.parent.name)
        trial_root = trial_meta.parent
        trial_info = json.loads(trial_meta.read_text())
        st.caption(f"{trial_info['sessions']} phiên · {trial_info['strategies']} cấu hình · "
                   f"{trial_info['source']} · Dữ liệu mô phỏng, đã dùng để nghiên cứu.")
        k_trial = st.radio("Quy mô danh mục", [1, 5], horizontal=True)
        group_trial = st.radio("Cửa sổ so sánh", ["Toàn kỳ", "Chung kỳ hiệu chỉnh"], horizontal=True)
        tag_trial = f"_k{k_trial}"
        scores_trial = pd.read_csv(trial_root / "results.csv").set_index("strategy")
        scores_trial = scores_trial[scores_trial.index.str.endswith(tag_trial)]
        full_trial = group_trial == "Toàn kỳ"
        scores_trial = scores_trial[(scores_trial.start == trial_info["start"]) == full_trial]
        st.caption("commit chốt mã và số lượng từ cuối phiên. omit1, omit3 chỉ đo độ nhạy sau khi đã biết kết quả."
                   if full_trial else "Các sổ khởi tạo bằng tiền mặt cùng ngày. raw là xác suất gốc. "
                   "matched yêu cầu đồng thuận và đủ lịch sử, không đặt ngưỡng xác suất.")
        st.dataframe(scores_trial[["start", "total_return", "cagr", "sharpe", "max_drawdown",
                                   "n_trades", "active", "blocked"]].style.format(
            {**{c: "{:.2%}" for c in ["total_return", "cagr", "max_drawdown", "active"]}, "sharpe": "{:.2f}"}))
        chosen_trial = st.multiselect("Đường NAV theo kỳ", list(scores_trial.index),
                                      default=[n + tag_trial for n in (["baseline", "commit", "stop"] if full_trial
                                                                       else ["same_start", "raw", "beta"])])
        if chosen_trial:
            nav_trial = pd.read_csv(trial_root / "nav.csv", index_col=0, parse_dates=True)
            st.line_chart(nav_trial[chosen_trial].dropna())
        files_trial = {"Khớp lệnh": "orders", "Hiệu chỉnh": "calibration", "Lãi lỗ theo mã": "attribution",
                       "Theo năm": "annual", "Tuổi tín hiệu": "age", "Theo kỳ hạn": "horizons",
                       "Kiểm định theo khối": "paired"}
        detail_trial = st.selectbox("Phân tích P23–P27", list(files_trial))
        data_trial = pd.read_csv(trial_root / (files_trial[detail_trial] + ".csv"))
        if "strategy" in data_trial:
            data_trial = data_trial[data_trial.strategy.isin(scores_trial.index)]
        if "model" in data_trial:
            data_trial = data_trial[data_trial.model == trial_info["models"][str(k_trial)]]
            st.caption("Thống kê tín hiệu tính theo mô hình trên toàn bộ các quan sát đủ điều kiện.")
        st.dataframe(data_trial)
    snapshots = sorted((get_path("reports") / "registry").glob("*/*/manifest.json"), reverse=True)
    if snapshots:
        st.subheader("Phiên bản mô hình và sổ theo dõi")
        manifest_trial = st.selectbox("Phiên bản và ngày chốt", snapshots,
                                      format_func=lambda p: f"{p.parent.name} · {p.parent.parent.name[:12]}")
        run_trial = json.loads(manifest_trial.read_text())
        st.caption(f"{run_trial['definition']['mode']} · Từ {run_trial['definition']['origin']} · "
                   f"{run_trial['sessions']} phiên · {run_trial['books']} sổ · {run_trial['fills']} lượt khớp")
        st.dataframe(pd.read_csv(manifest_trial.parent / "results.csv")[["strategy", "closed", "status", "total_return"]])
    trials = sorted((get_path("reports") / "reliability").glob("*/summary.json"), reverse=True)
    if trials:
        st.subheader("Độ tin cậy và chi phí giao dịch · P16–P22")
        source = st.selectbox("Kỳ đánh giá", trials, format_func=lambda p: p.parent.name)
        root = source.parent
        info = json.loads(source.read_text())
        st.caption(f"{info['sessions']} phiên từ {info['start']} đến {info['end']} · "
                   "Giá điều chỉnh, thanh khoản mô phỏng. Đã dùng kỳ này để nghiên cứu nhiều cấu hình.")
        slots_rel = st.radio("Số mã trong thử nghiệm", [1, 5], horizontal=True)
        suffix = f"_k{slots_rel}"
        stats_rel = pd.read_csv(root / "results.csv").set_index("strategy")
        stats_rel = stats_rel[stats_rel.index.str.endswith(suffix)]
        st.dataframe(stats_rel[["total_return", "cagr", "max_drawdown", "sharpe", "n_trades",
                                "active", "blocked_sells"]].style.format(
            {"total_return": "{:.2%}", "cagr": "{:.2%}", "max_drawdown": "{:.2%}",
             "sharpe": "{:.2f}", "active": "{:.1%}"}))
        series = pd.read_csv(root / "nav.csv", index_col=0, parse_dates=True)
        visible = st.multiselect("So sánh NAV", list(stats_rel.index) + ["vn30", "vnindex"],
                                 default=[n + suffix for n in ("baseline", "matched", "confidence")] + ["vn30"])
        if visible:
            st.line_chart(series[visible])
        st.caption("matched và confidence cùng yêu cầu đủ lịch sử và đồng thuận. Chỉ confidence thêm ngưỡng 50%. "
                   "Xác suất được đo trên ứng viên H60, khác tỷ lệ giao dịch thắng.")
        report_files = {"Hiệu chỉnh xác suất": "calibration", "Kiểm tra dịch chuyển": "drift",
                        "Lựa chọn nhóm biến": "selection", "Trọng số theo phiên": "dynamic_weights",
                        "Chênh lệch theo khối": "paired", "Lệnh bán chờ": "sell_queues",
                        "Độ nhạy khi bán một lô": "exit_stress"}
        detail = st.selectbox("Chi tiết kiểm định", [n for n, f in report_files.items() if (root / f"{f}.csv").exists()])
        detail_df = pd.read_csv(root / (report_files[detail] + ".csv"))
        if "strategy" in detail_df:
            detail_df = detail_df[detail_df.strategy.str.endswith(suffix)]
        st.dataframe(detail_df)
    shadows = sorted((get_path("reports") / "shadow").glob("*/summary.json"), reverse=True)
    if shadows:
        current_shadow = st.selectbox("Sổ mô phỏng song song", shadows, format_func=lambda p: p.parent.name)
        meta = json.loads(current_shadow.read_text())
        st.caption(f"Đến {meta['end']} · {meta['books']} sổ · {meta['sessions']} phiên sau mốc gốc · "
                   f"{meta['active_sessions']} phiên qua bộ lọc thị trường · {meta['fills']} lượt khớp")
        if not meta["fills"]:
            st.warning("Chưa khớp lệnh nào để đánh giá khả năng chọn mã.")
        else:
            st.dataframe(pd.read_csv(current_shadow.parent / "results.csv"))
    studies = sorted((get_path("reports") / "robustness").glob("*/complete.json"), reverse=True)
    if studies:
        st.subheader("Kiểm định độ ổn định")
        runfile = st.selectbox("Kết quả nghiên cứu", studies, format_func=lambda p: p.parent.name)
        folder = runfile.parent
        locked = pd.read_csv(folder / "holdout.csv")
        st.caption("Kiểm định theo cấu hình đã khóa. Mọi kết quả dùng dữ liệu giá điều chỉnh và khớp lệnh mô phỏng.")
        st.dataframe(locked[["strategy", "start", "end", "sessions", "closed", "total_return",
                             "benchmark", "max_drawdown", "verdict"]].style.format(
            {c: "{:.2%}" for c in ["total_return", "benchmark", "max_drawdown"]}))
        if locked.closed.sum() == 0:
            st.warning("Chưa đóng vị thế nào. Kết quả chưa cho biết chất lượng chọn mã.")
        gate = pd.read_csv(folder / "holdout_gate.csv", index_col=0, parse_dates=True)
        st.line_chart(gate[["vn30", "ma200"]])
        panels = {"Tách nguyên nhân H10": "bridge", "Độ nhạy theo seed": "ablation",
                  "Độ trùng mã đứng đầu": "signals", "Phân bổ vốn": "allocation",
                  "Xác suất quá khớp": "pbo", "Bootstrap theo khối": "bootstrap", "Trạng thái thị trường": "regime"}
        panel_name = st.selectbox("Phân tích trên tập phát triển", list(panels))
        table_path = folder / (panels[panel_name] + ".csv")
        table = pd.read_csv(table_path)
        if "k" in table:
            slots = st.radio("Số mã tối đa", [1, 5], horizontal=True)
            table = table[table.k == slots]
        if "strategy" in table:
            names = st.multiselect("Chiến lược", table.strategy.unique().tolist(),
                                   default=["ridge_h60_k1", "ensemble_h60_k5"])
            table = table[table.strategy.isin(names)]
        st.dataframe(table)
        st.caption("Lợi nhuận và tỷ lệ dùng thang thập phân. 0,01 tương ứng 1%. Bootstrap đo chênh lệch trung bình ngày so với VN30.")
        st.download_button("Tải bảng đang xem", table.to_csv(index=False), table_path.name)
    runs = sorted((get_path("reports") / "validation").glob("*/validation.json"), reverse=True)
    if runs:
        st.subheader("Kiểm định lịch sử HOSE")
        manifest = st.selectbox("Thí nghiệm", runs, format_func=lambda p: p.parent.name)
        info = json.loads(manifest.read_text(encoding="utf-8"))
        st.warning("Sàn giao dịch suy từ quý trước, giá đã điều chỉnh, thanh khoản mở cửa ước tính. Chỉ dùng nghiên cứu.")
        st.caption(f"{info['start']} → {info['end']} · {info['symbols']} mã · {info['rows']:,} quan sát")
        k = st.radio("Giới hạn danh mục", [1, 5], format_func=lambda n: f"{2*n} triệu đồng · {n} mã", horizontal=True)
        table = pd.read_csv(manifest.parent / "metrics.csv").set_index("strategy")
        subset = table.loc[table.k == k].sort_values("horizon")
        st.dataframe(subset[["horizon", "cagr", "max_drawdown", "sharpe", "rank_ic", "excess_t", "dsr_run",
                             "above", "below", "n_trades", "stale_marks"]].style.format(
            {c: "{:.2%}" for c in ["cagr", "max_drawdown", "above", "below"]}, precision=3, na_rep="—"))
        st.caption("above / below là lợi nhuận gộp theo trạng thái VN30 so với MA200 ở cuối phiên trước. "
                   "excess_t kiểm tra chênh lệch lợi nhuận ngày so với VN30. dsr_run chỉ xét các cấu hình lần này.")
        nav = pd.read_csv(manifest.parent / "nav.csv", index_col=0, parse_dates=True)
        view = st.multiselect("So sánh với chỉ số", [*subset.index, "vn30", "vnindex"],
                              default=["lightgbm_h10_k" + str(k), "vn30"])
        if view:
            st.line_chart(nav[view] - 1)
            st.line_chart(nav[view] / nav[view].cummax() - 1)
        with st.expander("Thông số và các kỳ kiểm định"):
            st.json(info)
        st.download_button("Tải kết quả kiểm định", (manifest.parent / "metrics.csv").read_bytes(), "metrics.csv")
    lab = get_path("reports") / "lab"
    paths = sorted(lab.glob("*/report.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if paths:
        st.subheader("So sánh mô hình trên cùng giai đoạn")
        chosen = st.selectbox("Lần chạy", paths, format_func=lambda p: p.parent.name)
        result = json.loads(chosen.read_text(encoding="utf-8"))
        if result["source"] == "DEMO":
            st.warning("Dữ liệu mô phỏng. Không dùng kết quả này để đánh giá hiệu suất trên HOSE.")
        elif result["source"] == "PROXY":
            st.warning("Giá điều chỉnh và danh sách mã hiện tại. Số lô và khả năng khớp chỉ là ước tính.")
        st.caption(f"{result['start']} → {result['end']} · {result['symbols']} mã · "
                   f"Vốn {vnd(result['settings']['capital'])} · VN30 {result['vn30_return']:+.2%}")
        summary = pd.DataFrame(result["trials"]).set_index("strategy")
        st.dataframe(summary[["rank_ic","ndcg","top_excess","total_return","sharpe","max_drawdown",
                              "n_trades","costs_vnd","stale_marks"]].style.format(
            {"rank_ic":"{:.3f}","ndcg":"{:.3f}","top_excess":"{:+.2%}","total_return":"{:+.2%}",
             "sharpe":"{:.2f}","max_drawdown":"{:.2%}","costs_vnd":"{:,.0f}"}, na_rep="—"), width="stretch")
        curves = pd.read_csv(chosen.parent / "equity.csv",index_col=0,parse_dates=True)
        selected = st.multiselect("Đường vốn", curves.columns.tolist(), default=[curves.columns[0],"VN30"])
        if selected:
            st.line_chart(curves[selected] / result["settings"]["capital"] - 1)
        with st.expander("Cấu hình, mốc huấn luyện và kiểm định"):
            st.json(result)
        st.download_button("Tải lịch sử khớp lệnh", (chosen.parent / "fills.csv").read_bytes(), "fills.csv")
    else:
        st.code("python -m src.research.lab --demo")
    st.write("Chi tiết và kết luận: `docs/RESEARCH_PLAN.md`.")
    cap = read_json("research/capital.json")
    if cap:
        df = pd.DataFrame(cap["rows"])
        st.subheader(f"Họ model_10 theo vốn (chỉ lô chẵn), VN30 mua giữ {cap['vn30_total']:.1%}")
        summary = df.groupby("capital").agg(tong_trung_vi=("total_return", "median"),
                                            maxdd_trung_vi=("max_drawdown", "median"),
                                            so_ma_tb=("avg_positions", "mean"))
        summary["thang_vn30"] = df.groupby("capital")["total_return"].apply(lambda x: f"{(x > cap['vn30_total']).sum()}/{len(x)}")
        summary.index = [f"{c / 1e6:.0f} triệu" for c in summary.index]
        st.dataframe(summary.style.format({"tong_trung_vi": "{:.1%}", "maxdd_trung_vi": "{:.1%}", "so_ma_tb": "{:.1f}"}),
                     width="stretch")
    combos = read_json("research/combos.json")
    if combos:
        df = pd.DataFrame(combos["trials"])
        best = df.sort_values("deflated_sharpe", ascending=False).groupby("signal").head(1)
        st.subheader(f"Cấu hình tốt nhất mỗi tín hiệu ({combos['n_trials']} lần thử, vốn 2 triệu)")
        st.dataframe(best[["signal", "k", "rebalance", "buffer", "overlay", "total_return", "max_drawdown",
                           "deflated_sharpe"]].style.format({"total_return": "{:.1%}", "max_drawdown": "{:.1%}",
                                                             "deflated_sharpe": "{:.2f}"}),
                     width="stretch", hide_index=True)
    if not cap and not combos and not paths:
        st.info("Chưa có kết quả nghiên cứu. Chạy: `python -m src.research.run all`")

# ---------------------------------------------------------------- nhật ký
with tab_runs:
    runs = query("SELECT id, started_at, finished_at, status, message FROM runs ORDER BY id DESC LIMIT 50")
    if runs.empty:
        st.info("Chưa có lần chạy nào.")
    else:
        import sqlite3 as _sq

        from daily_run import health_warnings
        with _sq.connect(get_path("database")) as _c:
            warns = health_warnings(_c)
        last_ok = runs.loc[runs["status"] == "success", "started_at"].max()
        c1, c2, c3 = st.columns(3)
        c1.metric("Lần thành công gần nhất", str(last_ok)[:16] if isinstance(last_ok, str) else "chưa có")
        c2.metric("Lỗi trong 50 lần gần nhất", int((runs["status"] == "failed").sum()))
        backups = sorted((get_path("database").parent / "backups").glob("stock_*.db"))
        c3.metric("Bản sao lưu", len(backups), help=backups[-1].name if backups else None)
        for w in warns:
            st.warning(w)
        if not warns:
            st.success("Hệ thống chạy bình thường")
        st.dataframe(runs, width="stretch", hide_index=True)
