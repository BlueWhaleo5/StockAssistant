"""Báo cáo tuần của tiền ảo: lợi nhuận từng danh mục, RankIC thực tế, độ lệch dữ liệu, sức khoẻ pipeline.

python -m src.paper.weekly                   in báo cáo tuần gần nhất đã khép lại
python -m src.paper.weekly --week 2026-W45   một tuần cụ thể
python -m src.paper.weekly --notify          gửi thêm qua các kênh thông báo

daily_run.py gọi maybe_report() sau mỗi lần chạy thành công: tuần gần nhất đã khép lại (có phiên thứ Sáu, hoặc
đã có phiên của tuần sau) mà chưa có file reports/weekly/<tuần>.txt thì tạo file đó và trả về nội dung để gửi.

Độ lệch dữ liệu (drift): so phân phối từng đầu vào của mô hình trong tuần với dữ liệu mô hình đã học
(3 năm trước ngày train) bằng PSI (population stability index): < 0,1 ổn, 0,1–0,25 lệch vừa, > 0,25 lệch lớn.
Đầu vào cấp thị trường (một giá trị cho cả phiên, ví dụ độ rộng) thì xem giá trị hiện tại nằm ở phân vị nào
của lịch sử. Lệch lớn không có nghĩa là sai, mà là mô hình đang gặp điều kiện ít thấy khi học, nên tin kém hơn.
"""
from __future__ import annotations

import argparse
import re
import sys

import numpy as np
import pandas as pd

from src import notify
from src.config import get_path, get_settings
from src.paper.live import MODEL_COLS, _load_model, _model_file, _vnd, is_shadow, live_ic
from src.storage.db import connect, init_db
from src.utils.console import utf8_stdout
from src.utils.logging import get_logger

log = get_logger(__name__)
PSI_WARN, PSI_ALERT = 0.1, 0.25
LATE_START = "15:45"          # lần chạy bắt đầu sau giờ này coi là trễ lịch (lịch 15:30)
DRIFT_SAMPLE = 200_000


# ------------------------------------------------------------------ tuần

def week_of(d) -> str:
    y, w, _ = pd.Timestamp(d).isocalendar()
    return f"{y}-W{w:02d}"


def complete_weeks(dates) -> list[str]:
    """Các tuần đã khép lại: có phiên thứ Sáu, hoặc đã có phiên của tuần sau."""
    dates = pd.DatetimeIndex(sorted(pd.to_datetime(list(dates))))
    weeks = list(dict.fromkeys(week_of(d) for d in dates))
    fridays = {week_of(d) for d in dates if d.weekday() == 4}
    return [w for i, w in enumerate(weeks) if w in fridays or i < len(weeks) - 1]


def _report_dir():
    p = get_path("reports") / "weekly"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ------------------------------------------------------------------ các phần của báo cáo

def portfolio_section(conn, week: str, s: dict) -> list[str]:
    eq = pd.read_sql("SELECT portfolio, date, equity FROM paper_equity ORDER BY date", conn)
    wide = eq.pivot(index="date", columns="portfolio", values="equity")
    wide.index = pd.to_datetime(wide.index)
    in_week = wide.index[[week_of(d) == week for d in wide.index]]
    if in_week.empty:
        return ["Không có phiên nào trong tuần."]
    start, end = in_week[0], in_week[-1]
    capital = s["paper"]["start_capital"]
    fills = pd.read_sql("SELECT portfolio, date, side, fees, net_return FROM paper_fills", conn)
    fills["date"] = pd.to_datetime(fills["date"])
    fills = fills[(fills["date"] >= start) & (fills["date"] <= end)]
    lines = [f"Phiên {start:%d/%m} → {end:%d/%m} ({len(in_week)} phiên)"]
    total = {}
    for name in wide.columns:
        col = wide[name].loc[:end].dropna()
        before = col.loc[:start - pd.Timedelta(days=1)]
        prev = before.iloc[-1] if len(before) else capital
        e = col.iloc[-1]
        dd = (col / col.cummax() - 1).min()
        total[name] = e / capital - 1
        f = fills[fills["portfolio"] == name]
        sells = f[f["side"] == "sell"]
        trade = f"{len(f)} lệnh, phí {_vnd(f['fees'].sum())}" if len(f) else "không giao dịch"
        if len(sells):
            trade += f", {int((sells['net_return'] > 0).sum())}/{len(sells)} lệnh bán có lãi"
        tag = " (bóng)" if is_shadow(s, name) else ""
        lines.append(f"- {name}{tag}: {_vnd(e)}, tuần {e / prev - 1:+.2%}, từ đầu {total[name]:+.2%}, "
                     f"sụt giảm sâu nhất {dd:.2%}; {trade}")
    main = next((n for n, c in s["paper"]["portfolios"].items() if "k" in c and not c.get("shadow")), None)
    if main in total and "etf" in total:
        lines.append(f"- {main} so với etf từ đầu: {total[main] - total['etf']:+.2%}")
    for name in total:
        if is_shadow(s, name) and main in total:
            lines.append(f"- {name} so với {main} từ đầu: {total[name] - total[main]:+.2%}")
    return lines


def ic_section(conn, s: dict) -> list[str]:
    h = s["paper"]["model_horizon"]
    ic = live_ic(conn)
    if not ic["days"]:
        first = conn.execute("SELECT MIN(trade_date) FROM predictions").fetchone()[0]
        if not first:
            return ["Chưa có dự đoán nào."]
        ready = pd.bdate_range(first, periods=h + 2)[-1]
        return [f"Chưa có: dự đoán cần {h + 1} phiên mới biết kết quả, dự kiến có số đầu tiên khoảng {ready:%d/%m}."]
    series = ic["series"]
    lines = [f"- RankIC trung bình {ic['mean']:.3f} trên {ic['days']} phiên, {ic['positive']:.0%} phiên dương "
             f"(nghiên cứu ngoài mẫu ≈ 0,044)"]
    indep = series.iloc[::h]                       # các ngày cách nhau h phiên: kết quả không chồng nhau
    if len(indep) >= 3 and indep.std() > 0:
        lines.append(f"- t-stat trên {len(indep)} điểm không chồng lấn: {indep.mean() / indep.std() * np.sqrt(len(indep)):.2f}"
                     " (cần ≳ 2 mới đáng tin; 3 tháng ≈ 6 điểm nên thường chưa đủ)")
    else:
        lines.append(f"- Mới {len(indep)} điểm không chồng lấn, chưa đủ để kiểm định")
    pred = pd.read_sql("SELECT trade_date, signal, actual_return FROM predictions WHERE actual_return IS NOT NULL AND model_version NOT GLOB 'replay_*'", conn)
    spread = pred.groupby("trade_date").apply(
        lambda g: g.loc[g["signal"] == 1, "actual_return"].mean() - g["actual_return"].mean()).dropna()
    if len(spread):
        lines.append(f"- Top {int(pred.groupby('trade_date')['signal'].sum().max())} mô hình chọn vượt trung bình "
                     f"{spread.mean():+.2%} mỗi {h} phiên, trước phí ({(spread > 0).mean():.0%} phiên dương)")
    return lines


class _Bins:
    """Ngưỡng chia theo phân vị của phân phối gốc, dùng lại để tính PSI cho nhiều mẫu."""

    def __init__(self, expected: np.ndarray, bins: int = 10):
        expected = expected[~np.isnan(expected)]
        self.ok = len(expected) >= 100
        if self.ok:
            self.edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)[1:-1]))
            self.e = np.clip(self._share(expected), 1e-4, None)

    def _share(self, x: np.ndarray) -> np.ndarray:
        return np.bincount(np.searchsorted(self.edges, x, side="right"), minlength=len(self.edges) + 1) / len(x)

    def psi(self, actual: np.ndarray) -> float:
        actual = actual[~np.isnan(actual)]
        if not self.ok or len(actual) < 20:
            return float("nan")
        a = np.clip(self._share(actual), 1e-4, None)
        return float(np.sum((a - self.e) * np.log(a / self.e)))


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population stability index với ngưỡng chia theo phân vị của `expected`."""
    return _Bins(expected, bins).psi(actual)


def drift(data: pd.DataFrame, train_end: pd.Timestamp, recent_dates, train_years: int, cols=MODEL_COLS,
          n_ref: int = 40) -> dict:
    """PSI của đầu vào cấp mã, phân vị của đầu vào cấp thị trường, tỉ lệ thiếu dữ liệu và số mã mỗi phiên.

    Đặc trưng chậm (động lượng 12 tháng, đỉnh 52 tuần) của mọi mã cùng trôi theo thị trường, nên một tuần bất kỳ
    so với 3 năm gộp lại vốn đã có PSI lớn. Vì vậy tính thêm `ref`: phân vị 95% PSI của n_ref cửa sổ cùng độ dài
    lấy ngẫu nhiên trong thời gian train. Chỉ coi là bất thường khi PSI tuần này vượt mức thường gặp đó."""
    train = data[(data["date"] > train_end - pd.DateOffset(years=train_years)) & (data["date"] <= train_end)]
    recent_dates = pd.to_datetime(list(recent_dates))
    recent = data[data["date"].isin(recent_dates)]
    if train.empty or recent.empty:
        return {}
    sample = train.sample(min(len(train), DRIFT_SAMPLE), random_state=0)
    train_dates = np.array(sorted(train["date"].unique()))
    width = max(len(recent_dates), 1)
    rng = np.random.default_rng(0)
    starts = rng.choice(len(train_dates) - width + 1, size=min(n_ref, len(train_dates) - width + 1), replace=False)
    windows = [train[train["date"].isin(train_dates[i:i + width])] for i in starts]
    stock, ref, market, missing = {}, {}, {}, {}
    for c in cols:
        if recent.groupby("date")[c].nunique().max() <= 1:          # một giá trị cho cả phiên: cấp thị trường
            hist = train.groupby("date")[c].first().dropna()
            now = recent.groupby("date")[c].first().dropna()
            if len(hist) and len(now):
                market[c] = float((hist < now.iloc[-1]).mean())
        else:
            bins = _Bins(sample[c].to_numpy(float))
            stock[c] = bins.psi(recent[c].to_numpy(float))
            past = [bins.psi(w[c].to_numpy(float)) for w in windows]
            past = [p for p in past if not np.isnan(p)]
            ref[c] = float(np.quantile(past, 0.95)) if past else float("nan")
        gap = recent[c].isna().mean() - train[c].isna().mean()
        if gap > 0.05:
            missing[c] = float(gap)
    per_day_recent = recent.groupby("date").size().mean()
    per_day_train = train[train["date"].isin(train_dates[-60:])].groupby("date").size().mean()
    psi_s = pd.Series(stock).dropna().sort_values(ascending=False)
    return {"psi": psi_s, "ref": pd.Series(ref).reindex(psi_s.index), "market": market, "missing": missing,
            "coverage": (per_day_recent, per_day_train)}


def unusual(d: dict) -> pd.Series:
    """Đầu vào lệch bất thường: PSI > 0,1 và vượt mức thường gặp (phân vị 95% của các cửa sổ trong lịch sử)."""
    p, ref = d["psi"], d["ref"]
    return p[(p > PSI_WARN) & (p > ref.fillna(PSI_ALERT))]


def drift_section(week_dates, s: dict) -> list[str]:
    saved = _load_model(_model_file())
    if saved is None:
        return ["Không đọc được mô hình đã lưu."]
    path = get_path("processed") / "research.parquet"
    data = pd.read_parquet(path, columns=["date", "symbol", *MODEL_COLS])
    trained_at = pd.Timestamp(saved["trained_at"])
    d = drift(data, trained_at, week_dates, s["validation"]["train_years"])
    if not d:
        return ["Chưa đủ dữ liệu để so."]
    p, ref, odd = d["psi"], d["ref"], unusual(d)
    num = lambda v: f"{v:.2f}".replace(".", ",")  # noqa: E731
    lines = [f"So với dữ liệu mô hình đã học (đến {trained_at:%d/%m/%Y}), {len(p)} đầu vào cấp mã:"]
    if len(odd):
        lines.append("- Lệch bất thường (vượt mức thường gặp trong lịch sử): "
                     + ", ".join(f"{k} {num(v)} (thường ≤ {num(ref[k])})" for k, v in odd.items()))
    else:
        lines.append("- Không đầu vào nào lệch quá mức thường gặp trong lịch sử")
    big = p[(p > PSI_ALERT) & ~p.index.isin(odd.index)]
    if len(big):
        lines.append("- PSI > 0,25 nhưng vẫn trong mức thường gặp (đặc trưng chậm, trôi theo thị trường): "
                     + ", ".join(big.index[:8]) + (" …" if len(big) > 8 else ""))
    for c, q in d["market"].items():
        flag = " ← hiếm gặp khi train" if q < 0.02 or q > 0.98 else ""
        lines.append(f"- {c} (cấp thị trường) ở phân vị {q:.0%} của lịch sử train{flag}")
    if d["missing"]:
        lines.append("- Thiếu dữ liệu tăng: " + ", ".join(f"{k} +{v:.0%}" for k, v in d["missing"].items()))
    now, before = d["coverage"]
    flag = " ← giảm, kiểm tra nguồn dữ liệu" if now < 0.9 * before else ""
    lines.append(f"- Số mã có đủ đầu vào mỗi phiên: {now:.0f} (60 phiên cuối lúc train: {before:.0f}){flag}")
    if len(odd) >= 5 or (now < 0.9 * before):
        lines.append("→ Nhiều tín hiệu bất thường: xem lại dữ liệu trước khi tin vào xếp hạng tuần tới.")
    return lines


def runs_section(conn, week: str) -> list[str]:
    runs = pd.read_sql("SELECT started_at, finished_at, status, message FROM runs", conn)
    if runs.empty:
        return ["Chưa có lần chạy nào."]
    runs["start"] = pd.to_datetime(runs["started_at"].str[:19])
    runs = runs[[week_of(d) == week for d in runs["start"]]]
    if runs.empty:
        return ["Không có lần chạy nào trong tuần."]
    counts = runs["status"].value_counts()
    secs = runs["message"].fillna("").str.extract(r"\((\d+) giây\)$")[0].astype(float)
    late = runs[runs["start"].dt.strftime("%H:%M") > LATE_START]
    lines = [f"- {len(runs)} lần chạy: " + ", ".join(f"{k} {v}" for k, v in counts.items())
             + (f"; trung bình {secs.mean() / 60:.1f} phút" if secs.notna().any() else "")]
    if len(late):
        lines.append("- Bắt đầu trễ lịch 15:30: " + ", ".join(f"{d:%d/%m %H:%M}" for d in late["start"])
                     + " (máy ngủ/tắt lúc 15:30? xem Task Scheduler)")
    failed = runs[runs["status"] == "failed"]
    for _, r in failed.iterrows():
        lines.append(f"- Lỗi {r['start']:%d/%m}: {str(r['message'])[:150]}")
    return lines


# ------------------------------------------------------------------ ghép báo cáo

def build(week: str | None = None) -> tuple[str, str] | None:
    """(tuần, nội dung) của tuần chỉ định, hoặc tuần gần nhất đã khép lại; None nếu chưa có tuần nào."""
    s = get_settings()
    init_db()
    with connect() as conn:
        dates = [d for (d,) in conn.execute("SELECT DISTINCT date FROM paper_equity ORDER BY date")]
        if not dates:
            return None
        if week is None:
            done = complete_weeks(dates)
            if not done:
                return None
            week = done[-1]
        week_dates = [d for d in dates if week_of(d) == week]
        sections = [
            ("DANH MỤC", portfolio_section(conn, week, s)),
            ("MÔ HÌNH: KẾT QUẢ THẬT CỦA DỰ ĐOÁN", ic_section(conn, s)),
            ("ĐỘ LỆCH DỮ LIỆU ĐẦU VÀO", _safe(drift_section, week_dates, s)),
            ("VẬN HÀNH", runs_section(conn, week)),
        ]
    lines = [f"StockAssistant – Báo cáo tuần {week}"]
    for title, body in sections:
        lines += ["", f"■ {title}", *body]
    lines += ["", "Nhắc: đây là giai đoạn kiểm chứng 3 tháng, không đổi cấu hình theo kết quả một vài tuần."]
    return week, "\n".join(lines)


def _safe(fn, *args) -> list[str]:
    try:
        return fn(*args)
    except Exception as exc:  # noqa: BLE001 - một phần lỗi không làm mất cả báo cáo
        log.exception("Phần %s của báo cáo tuần lỗi", fn.__name__)
        return [f"(Lỗi khi tính: {type(exc).__name__}: {exc})"]


def save(week: str, text: str):
    path = _report_dir() / f"{week}.txt"
    path.write_text(text, encoding="utf-8")
    return path


def maybe_report() -> str | None:
    """Tuần gần nhất đã khép lại mà chưa có báo cáo thì tạo, lưu và trả về nội dung; ngược lại None."""
    with connect() as conn:
        dates = [d for (d,) in conn.execute("SELECT DISTINCT date FROM paper_equity ORDER BY date")]
    done = complete_weeks(dates) if dates else []
    if not done or (_report_dir() / f"{done[-1]}.txt").exists():
        return None
    built = build(done[-1])
    if built is None:
        return None
    week, text = built
    log.info("Báo cáo tuần %s: %s", week, save(week, text))
    return text


def main() -> None:
    utf8_stdout()
    parser = argparse.ArgumentParser(description="Báo cáo tuần của tiền ảo")
    parser.add_argument("--week", help="tuần ISO, ví dụ 2026-W45 (mặc định: tuần gần nhất đã khép lại)")
    parser.add_argument("--notify", action="store_true", help="gửi qua các kênh thông báo trong .env")
    args = parser.parse_args()
    if args.week and not re.fullmatch(r"\d{4}-W\d{2}", args.week):
        sys.exit("--week phải có dạng 2026-W45")
    out = build(args.week)
    if out is None:
        sys.exit("Chưa có tuần nào đã khép lại.")
    week, text = out
    print(text)
    print(f"\nĐã lưu {save(week, text)}")
    if args.notify:
        notify.send(text, title=f"StockAssistant – Báo cáo tuần {week}")


if __name__ == "__main__":
    main()
