"""Chạy thử bằng tiền ảo hằng ngày (cấu hình settings.paper, chọn từ docs/RESEARCH_PLAN.md).

python -m src.paper.live init [--reset]   tạo danh mục ảo, đặt lệnh đầu tiên cho phiên sau
python -m src.paper.live daily            xử lý các phiên mới (daily_run.py gọi hàm này)
python -m src.paper.live status           in tình hình hiện tại

Mỗi phiên mới: khớp lệnh chờ ở giá mở cửa → định giá theo giá đóng cửa → đặt lệnh cho phiên sau.
Máy tắt vài ngày thì lần chạy sau xử lý bù từng phiên theo thứ tự. Trước settings.paper.data_ready_hour,
phiên hôm nay chưa chốt nên chỉ xử lý đến phiên trước.

Khác nghiên cứu một điểm: khi chọn mã, loại thêm mã đang bị cảnh báo/kiểm soát/hạn chế/tạm ngừng theo
ảnh chụp trạng thái hiện tại (nghiên cứu không có lịch sử trạng thái nên không lọc được).
"""
from __future__ import annotations

import argparse
import json

import pandas as pd

from src import notify
from src.config import get_path, get_settings
from src.data.universe import as_of
from src.features.build import FEATURES
from src.paper.engine import Book, Quote
from src.research.factors import FACTOR_NAMES
from src.research.model import predict, rank_label, train_latest
from src.storage.db import connect, init_db
from src.utils.logging import get_logger
from src.utils.safety import UnsafeError, load_pickle, save_pickle

log = get_logger(__name__)
MODEL_COLS = FEATURES + FACTOR_NAMES


class Market:
    """Đọc giá gốc theo mã, có cache."""

    def __init__(self):
        self.raw = get_path("raw")
        self.cache: dict[str, pd.DataFrame] = {}

    def frame(self, sym: str) -> pd.DataFrame | None:
        if sym not in self.cache:
            path = self.raw / f"{sym}.parquet"
            self.cache[sym] = pd.read_parquet(path).set_index("date").sort_index() if path.exists() else None
        return self.cache[sym]

    def quote(self, sym: str, date: pd.Timestamp) -> Quote | None:
        df = self.frame(sym)
        if df is None:
            return None
        before = df.loc[df.index < date, "close"]
        prev = float(before.iloc[-1]) if len(before) else None
        if date not in df.index:
            return Quote(None, None, None, 0, prev)
        r = df.loc[date]
        return Quote(float(r["open"]), None, None, float(r["volume"]), prev)

    def close(self, sym: str, date: pd.Timestamp) -> float | None:
        df = self.frame(sym)
        if df is None:
            return None
        s = df.loc[df.index <= date, "close"]
        return float(s.iloc[-1]) if len(s) else None


# ------------------------------------------------------------------ mô hình

def _model_file():
    return get_path("models") / "paper_model.pkl"


def mature_data(data: pd.DataFrame, latest: pd.Timestamp, h: int) -> pd.DataFrame:
    # fwd_ret was computed on the full panel. A date filter alone leaks its endpoint.
    sessions = pd.DatetimeIndex(data.loc[data["date"] <= latest, "date"].unique()).sort_values()
    return data[data["date"].isin(sessions[:-(h + 1)])].copy()


def ensure_model(data: pd.DataFrame, s: dict, latest: pd.Timestamp) -> list:
    """Nạp mô hình; train lại nếu chưa có hoặc đã qua retrain_sessions phiên kể từ lần train trước."""
    p = s["paper"]
    path = _model_file()
    signature = (p["model_seeds"], s["validation"]["train_years"], MODEL_COLS, "pit-v1")
    saved = _load_model(path)
    if saved is not None:
        trained_at = pd.Timestamp(saved["trained_at"])
        age = data.loc[(data["date"] > trained_at) & (data["date"] <= latest), "date"].nunique()
        if trained_at <= latest and saved.get("signature") == signature and age < p["retrain_sessions"] and saved["horizon"] == p["model_horizon"]:
            return saved["models"]
    h = p["model_horizon"]
    hist = mature_data(data, latest, h)
    label = f"rank_label_{h}"
    hist[label] = rank_label(hist, f"fwd_ret_{h}")
    log.info("Train lại mô hình xếp hạng %d phiên trên dữ liệu đến %s", h, f"{latest:%Y-%m-%d}")
    models = train_latest(hist, MODEL_COLS, label, s["validation"]["train_years"], gap=h + 1, seeds=p["model_seeds"])
    save_pickle(path, {"signature": signature, "trained_at": f"{latest:%Y-%m-%d}", "horizon": h, "models": models})
    return models


def _load_model(path) -> dict | None:
    """Mô hình đã lưu, hoặc None nếu chưa có / mã băm không khớp (khi đó train lại, không nạp file lạ)."""
    if not path.exists():
        return None
    try:
        return load_pickle(path)
    except UnsafeError as exc:
        log.warning("%s – sẽ train lại", exc)
        return None


def _model_version() -> str:
    saved = _load_model(_model_file())
    return "rank_pit1_" + saved["trained_at"] if saved else "none"


def _main_k(s: dict) -> int:
    return next((c["k"] for c in s["paper"]["portfolios"].values() if "k" in c), 5)


def ranked_symbols(data: pd.DataFrame, date: pd.Timestamp, models: list, s: dict) -> list[str]:
    return list(ranked_scores(data, date, models, s)["symbol"])


def ranked_scores(data: pd.DataFrame, date: pd.Timestamp, models: list, s: dict) -> pd.DataFrame:
    """(symbol, score) của các mã được phép mua ngày `date`, điểm cao trước."""
    rows = data[data["date"] == date]
    uni = s["universe"]
    blocked = set(uni.get("exclude") or [])
    snap = as_of(date)
    if snap is not None:
        bad = set(uni.get("exclude_status") or []) | set(uni.get("watch_status") or [])
        allowed = snap.loc[~snap["status"].isin(bad), "symbol"]
        rows = rows[rows["symbol"].isin(allowed)]
    else:
        log.warning("Không có ảnh danh sách mã đến %s, bỏ qua xếp hạng", date)
        return pd.DataFrame(columns=["symbol", "score"])
    rows = rows[~rows["symbol"].isin(blocked)]
    if rows.empty:
        return pd.DataFrame(columns=["symbol", "score"])
    score = predict(models, rows[MODEL_COLS])
    return (rows[["symbol"]].assign(score=score).sort_values(["score", "symbol"], ascending=[False, True]).reset_index(drop=True))


def log_predictions(conn, date: pd.Timestamp, scores: pd.DataFrame, k: int, version: str) -> None:
    """Lưu điểm mọi mã để sau horizon phiên đối chiếu với lợi nhuận thật (RankIC thực tế)."""
    ds = f"{date:%Y-%m-%d}"
    conn.executemany("INSERT OR IGNORE INTO predictions (trade_date, symbol, probability, signal, model_version, "
                     "actual_return) VALUES (?, ?, ?, ?, ?, NULL)",
                     [(ds, r.symbol, float(r.score), int(i < k), version) for i, r in enumerate(scores.itertuples())])


def update_actuals(conn, data: pd.DataFrame, horizon: int) -> int:
    """Điền lợi nhuận thật (mở cửa t+1 → mở cửa t+1+horizon) cho các dự đoán đã đủ phiên."""
    pending = pd.read_sql("SELECT trade_date, symbol FROM predictions WHERE actual_return IS NULL", conn)
    if pending.empty:
        return 0
    known = data[["date", "symbol", f"fwd_ret_{horizon}"]].dropna()
    known = known.assign(trade_date=known["date"].dt.strftime("%Y-%m-%d"))
    done = pending.merge(known, on=["trade_date", "symbol"])
    conn.executemany("UPDATE predictions SET actual_return = ? WHERE trade_date = ? AND symbol = ?",
                     [(float(r[3]), r[0], r[1]) for r in done[["trade_date", "symbol", "date", f"fwd_ret_{horizon}"]]
                      .itertuples(index=False)])
    return len(done)


def live_ic(conn) -> dict:
    """RankIC thực tế theo ngày từ các dự đoán đã có lợi nhuận thật."""
    df = pd.read_sql("SELECT trade_date, probability, actual_return FROM predictions WHERE actual_return IS NOT NULL AND model_version NOT GLOB 'replay_*'", conn)
    if df.empty:
        return {"days": 0}
    ic = df.groupby("trade_date").apply(
        lambda g: g["probability"].rank().corr(g["actual_return"].rank()) if len(g) >= 10 else float("nan")).dropna()
    return {"days": int(len(ic)), "mean": float(ic.mean()) if len(ic) else float("nan"),
            "positive": float((ic > 0).mean()) if len(ic) else float("nan"), "series": ic}


def overlay_in(rule: str | None, date: pd.Timestamp, market: Market) -> bool:
    if not rule:
        return True
    sym, cond = rule.split(">")
    window = int(cond.replace("MA", ""))
    df = market.frame(sym)
    if df is None:
        return False
    close = df.loc[df.index <= date, "close"]
    return len(close) >= window and float(close.iloc[-1]) > float(close.tail(window).mean())


# ------------------------------------------------------------------ danh mục

def new_book(name: str, cfg: dict, capital: float) -> Book:
    if "symbol" in cfg:
        return Book(name, capital, k=1, rebalance=10**6, buffer=1)
    return Book(name, capital, k=cfg["k"], rebalance=cfg["rebalance"], buffer=cfg["buffer"])


def make_books(s: dict) -> dict[str, Book]:
    p = s["paper"]
    return {name: new_book(name, cfg, p["start_capital"]) for name, cfg in p["portfolios"].items()}


def is_shadow(s: dict, name: str) -> bool:
    """Danh mục bóng: chạy song song chỉ để so sánh, không phải cấu hình chính."""
    return bool(s["paper"]["portfolios"].get(name, {}).get("shadow"))


def stored_ranking(conn, date: pd.Timestamp) -> list[str]:
    """Danh sách xếp hạng đã dùng thật ngày `date` (bảng predictions, phiên bản mô hình mới nhất của ngày đó)."""
    ds = f"{date:%Y-%m-%d}"
    rows = conn.execute("SELECT symbol FROM predictions WHERE trade_date = ? AND model_version = "
                        "(SELECT MAX(model_version) FROM predictions WHERE trade_date = ?) "
                        "ORDER BY probability DESC, symbol", (ds, ds)).fetchall()
    return [r[0] for r in rows]


def add_new_books(conn, books: dict[str, Book], s: dict, market: Market) -> list[str]:
    """Danh mục mới thêm vào settings.paper.portfolios sau khi tiền ảo đã chạy: chạy lại từ phiên đầu tiên
    bằng đúng danh sách xếp hạng đã lưu, để so sánh cùng khoảng thời gian với các danh mục cũ.

    Không train hay chấm điểm lại, nên kết quả giống hệt như thể danh mục có mặt từ đầu (trừ khi xếp hạng
    của một phiên bị thiếu trong bảng predictions: phiên đó danh mục mới không mua gì)."""
    p = s["paper"]
    dates = [pd.Timestamp(d) for (d,) in conn.execute("SELECT DISTINCT date FROM paper_equity ORDER BY date")]
    added = []
    for name, cfg in p["portfolios"].items():
        if name in books or not dates:
            continue
        book = new_book(name, cfg, p["start_capital"])
        for i, date in enumerate(dates):
            ranked = stored_ranking(conn, date)
            if not ranked and "symbol" not in cfg:
                log.warning("%s: thiếu xếp hạng phiên %s, phiên này không mua", name, f"{date:%Y-%m-%d}")
            fills, eq, in_mkt = process(book, cfg, date, market, ranked, s["costs"], first=i == 0)
            _record(conn, book, date, fills, eq, in_mkt)
        books[name] = book
        added.append(name)
        log.info("Thêm danh mục %s, chạy lại %d phiên từ %s: %s", name, len(dates), f"{dates[0]:%Y-%m-%d}",
                 _vnd(book.equity()))
    return added


def load_books(conn) -> dict[str, Book]:
    rows = conn.execute("SELECT portfolio, state_json FROM paper_state").fetchall()
    return {name: Book.from_dict(json.loads(js)) for name, js in rows}


def save_books(conn, books: dict[str, Book]) -> None:
    now = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds")
    for name, b in books.items():
        conn.execute("INSERT OR REPLACE INTO paper_state VALUES (?, ?, ?)", (name, now, json.dumps(b.to_dict())))


def process(book: Book, cfg: dict, date: pd.Timestamp, market: Market, ranked: list[str], costs: dict,
            first: bool = False) -> tuple[list[dict], float, bool]:
    ds = f"{date:%Y-%m-%d}"
    fills = []
    if not first:
        syms = set(book.positions) | set(book.to_sell) | set(book.to_buy)
        fills = book.fill(ds, {s: market.quote(s, date) for s in syms}, costs)
    book.mark(ds, {s: market.close(s, date) for s in book.positions})
    in_market = overlay_in(cfg.get("overlay"), date, market)
    book.decide([cfg["symbol"]] if "symbol" in cfg else ranked, in_market)
    return fills, book.equity(), in_market


def _record(conn, book: Book, date: pd.Timestamp, fills: list[dict], equity: float, in_market: bool) -> None:
    conn.execute("INSERT OR REPLACE INTO paper_equity VALUES (?, ?, ?, ?, ?, ?)",
                 (book.name, f"{date:%Y-%m-%d}", equity, book.cash, len(book.positions), int(in_market)))
    for f in fills:
        conn.execute("INSERT INTO paper_fills (portfolio, date, symbol, side, shares, price, value, fees, net_return,"
                     " entry_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (book.name, f["date"], f["symbol"], f["side"], f["shares"], f["price"], f["value"], f["fees"],
                      f["net_return"], f["entry_date"]))


def _sessions(s: dict) -> pd.DatetimeIndex:
    idx = pd.read_parquet(get_path("raw") / f"{s['market']['index']}.parquet", columns=["date"])
    return pd.DatetimeIndex(idx["date"]).sort_values()


def cutoff(s: dict, now: pd.Timestamp | None = None) -> pd.Timestamp:
    now = now or pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None)
    today = now.normalize()
    return today if now.hour >= s["paper"]["data_ready_hour"] else today - pd.Timedelta(days=1)


def _dataset() -> pd.DataFrame:
    return pd.read_parquet(get_path("processed") / "research.parquet")


def init(reset: bool = False) -> str:
    s = get_settings()
    init_db()
    data = _dataset()
    latest = min(_sessions(s)[_sessions(s) <= cutoff(s)].max(), data["date"].max())
    with connect() as conn:
        if load_books(conn) and not reset:
            raise SystemExit("Đã có danh mục ảo. Dùng --reset để xoá và tạo lại.")
        for table in ["paper_state", "paper_equity", "paper_fills"]:
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM predictions")
        books = make_books(s)
        models = ensure_model(data, s, latest)
        scores = ranked_scores(data, latest, models, s)
        version = _model_version()
        if latest < pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize():
            version = "replay_" + version
        log_predictions(conn, latest, scores, _main_k(s), version)
        ranked = list(scores["symbol"])
        market = Market()
        for name, book in books.items():
            fills, eq, in_mkt = process(book, s["paper"]["portfolios"][name], latest, market, ranked, s["costs"], first=True)
            _record(conn, book, latest, fills, eq, in_mkt)
        save_books(conn, books)
        return report(conn, books, latest, s, market, title="Khởi tạo danh mục ảo")


def daily(now: pd.Timestamp | None = None) -> str | None:
    """Xử lý các phiên mới. Trả về báo cáo, hoặc None nếu không có phiên mới."""
    s = get_settings()
    init_db()
    data = _dataset()
    with connect() as conn:
        books = load_books(conn)
        if not books:
            raise SystemExit("Chưa có danh mục ảo. Chạy: python -m src.paper.live init")
        market = Market()
        if add_new_books(conn, books, s, market):
            save_books(conn, books)
        done = min(pd.Timestamp(b.last_date) for b in books.values())
        sessions = _sessions(s)
        todo = sessions[(sessions > done) & (sessions <= cutoff(s, now)) & (sessions <= data["date"].max())]
        if todo.empty:
            log.info("Không có phiên mới sau %s", f"{done:%Y-%m-%d}")
            return None
        today = (now if now is not None else pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None)).normalize()
        for date in todo:
            models = ensure_model(data, s, date)
            version = ("" if date == today else "replay_") + _model_version()
            scores = ranked_scores(data, date, models, s)
            log_predictions(conn, date, scores, _main_k(s), version)
            ranked = list(scores["symbol"])
            for name, book in books.items():
                if pd.Timestamp(book.last_date) >= date:
                    continue
                fills, eq, in_mkt = process(book, s["paper"]["portfolios"][name], date, market, ranked, s["costs"])
                _record(conn, book, date, fills, eq, in_mkt)
            log.info("Tiền ảo: đã xử lý phiên %s", f"{date:%Y-%m-%d}")
        save_books(conn, books)
        h = s["paper"]["model_horizon"]
        filled = update_actuals(conn, mature_data(data, todo[-1], h), h)
        if filled:
            log.info("Đã điền lợi nhuận thật cho %d dự đoán", filled)
        return report(conn, books, todo[-1], s, market)


def _vnd(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") + " đ"


def report(conn, books: dict[str, Book], date: pd.Timestamp, s: dict, market: Market, title: str = "Tiền ảo") -> str:
    ds = f"{date:%Y-%m-%d}"
    lines = [f"StockAssistant – {title}, phiên {ds}"]
    if conn.execute("SELECT 1 FROM predictions WHERE model_version GLOB 'replay_*' LIMIT 1").fetchone():
        lines.append("Có phiên chạy bù trong lịch sử danh mục. RankIC trực tiếp loại dự báo chạy bù.")
    for name, b in books.items():
        start = conn.execute("SELECT MIN(date) FROM paper_equity WHERE portfolio = ?", (name,)).fetchone()[0]
        tag = " (bóng, chỉ để so sánh)" if is_shadow(s, name) else ""
        lines.append(f"{name}{tag}: {_vnd(b.equity())} ({b.equity() / b.capital - 1:+.1%} từ {start}), "
                     f"tiền mặt {_vnd(b.cash)}, chờ về {_vnd(sum(v for _, v in b.receivables))}")
    for rule in dict.fromkeys(cfg["overlay"] for cfg in s["paper"]["portfolios"].values() if cfg.get("overlay")):
        lines.append(f"Thị trường ({rule}): {'trong thị trường' if overlay_in(rule, date, market) else 'ĐỨNG NGOÀI, giữ tiền'}")
    fills = [f for f in conn.execute("SELECT portfolio, side, symbol, shares, price, net_return FROM paper_fills "
                                     "WHERE date = ?", (ds,)).fetchall() if not is_shadow(s, f[0])]
    if fills:
        lines.append("Khớp phiên này: " + "; ".join(
            f"{p} {'MUA' if side == 'buy' else 'BÁN'} {sym} {sh} cp @ {px:.2f}"
            + (f" ({r:+.1%})" if r is not None else "") for p, side, sym, sh, px, r in fills))
    for name, b in books.items():
        if is_shadow(s, name):
            continue
        if b.positions:
            held = [f"{sym} {p['shares']} cp ({p['last_price'] * p['shares'] * 1000 / p['cost'] - 1:+.1%})"
                    for sym, p in sorted(b.positions.items())]
            lines.append(f"Đang giữ ({name}): " + ", ".join(held))
        orders = []
        if b.to_sell:
            orders.append("bán " + ", ".join(b.to_sell))
        if b.to_buy:
            slots = b.k - len(set(b.positions) - set(b.to_sell))
            orders.append(f"mua tối đa {slots} mã theo thứ tự: " + ", ".join(b.to_buy[:slots + 3]))
        if orders:
            lines.append(f"Lệnh phiên sau ({name}): " + "; ".join(orders))
    held = sorted({sym for name, b in books.items() if not is_shadow(s, name) for sym in b.positions})
    warnings = held_warnings(date, held, s)
    if warnings:
        lines.append("Cảnh báo mã đang giữ: " + "; ".join(warnings))
    ic = live_ic(conn)
    if ic["days"]:
        lines.append(f"RankIC thực tế của mô hình: {ic['mean']:.3f} trên {ic['days']} phiên "
                     f"({ic['positive']:.0%} phiên dương; kiểm chứng ngoài mẫu ≈ 0,04)")
    return "\n".join(lines)


def held_warnings(date: pd.Timestamp, held: list[str], s: dict) -> list[str]:
    """Cảnh báo giảm của bộ lọc (giảm sàn, bị bán mạnh) cho các mã đang giữ."""
    if not held:
        return []
    from src.screener.scan import explain, scan

    path = get_path("processed") / "features.parquet"
    if not path.exists():
        return []
    feats = pd.read_parquet(path, filters=[("date", "==", date)])
    warn = scan(feats, date, s)
    warn = warn[(warn["group"] == "warn") & warn["symbol"].isin(held)]
    return [f"{r['symbol']}: {explain(r, s)}" for _, r in warn.iterrows()]


def status() -> str:
    s = get_settings()
    init_db()
    with connect() as conn:
        books = load_books(conn)
        if not books:
            return "Chưa có danh mục ảo. Chạy: python -m src.paper.live init"
        date = pd.Timestamp(max(b.last_date for b in books.values()))
        text = report(conn, books, date, s, Market(), title="Tình hình tiền ảo")
        eq = pd.read_sql("SELECT portfolio, date, equity FROM paper_equity ORDER BY date", conn)
    if not eq.empty:
        wide = eq.pivot(index="date", columns="portfolio", values="equity")
        text += f"\n\nLịch sử giá trị ({len(wide)} phiên):\n" + (wide / 1e6).round(3).tail(15).to_string() + "\n(triệu đồng)"
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy thử bằng tiền ảo")
    parser.add_argument("action", choices=["init", "daily", "status"])
    parser.add_argument("--reset", action="store_true", help="xoá danh mục ảo cũ khi init")
    parser.add_argument("--notify", action="store_true", help="gửi báo cáo qua các kênh thông báo trong .env")
    args = parser.parse_args()
    if args.action == "init":
        text = init(args.reset)
    elif args.action == "daily":
        text = daily() or "Không có phiên mới."
    else:
        text = status()
    print(text)
    if args.notify and text:
        notify.send(text)


if __name__ == "__main__":
    main()
