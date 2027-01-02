"""Daily point-in-time research inputs. All prices in thousands of VND."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.backtest.screener import forward_returns, load_panel
from src.features.build import build_features
from src.research.factors import compute_factors

KEY = ["date", "symbol"]
PRICES = ["open", "high", "low", "close"]
SLOW = ["ep", "sue", "ni_yoy_eq"]


def validate(raw: pd.DataFrame, *, proxy: bool = False) -> pd.DataFrame:
    required = {
        *KEY,
        *PRICES,
        "volume",
        "eligible",
        "vn30",
        "vnindex",
        "reference",
        "split",
        "dividend",
        "pay_date",
        "open_capacity",
    }
    if missing := required.difference(raw):
        raise ValueError(f"Thiếu cột: {sorted(missing)}")
    x = raw.copy()
    for c in ["date", "pay_date"]:
        x[c] = pd.to_datetime(x[c], errors="raise").dt.normalize()
    if x.empty or x[KEY].isna().any().any() or x.duplicated(KEY).any():
        raise ValueError("Thiếu hoặc trùng khoá date/symbol")
    if not x.symbol.astype(str).str.fullmatch(r"[A-Z0-9]{2,12}").all():
        raise ValueError("Mã không hợp lệ")
    x["symbol"] = x.symbol.astype(str)
    for c in [*PRICES, "vn30", "vnindex", "reference", "split", "volume", "dividend", "open_capacity"]:
        x[c] = pd.to_numeric(x[c], errors="raise").astype(float)
        if not np.isfinite(x[c]).all() or (x[c] < 0).any():
            raise ValueError(f"Dữ liệu không hợp lệ: {c}")
    if (x[[*PRICES, "vn30", "vnindex", "reference", "split"]] <= 0).any().any():
        raise ValueError("Giá và hệ số chia tách phải dương")
    if (x.high < x[["open", "low", "close"]].max(axis=1)).any() or (x.low > x[["open", "close"]].min(axis=1)).any():
        raise ValueError("OHLC không hợp lệ")
    if not x.eligible.isin([0, 1]).all() or (x.groupby("date")[["vn30", "vnindex"]].nunique() > 1).any().any():
        raise ValueError("Sai trạng thái niêm yết hoặc chỉ số theo ngày")
    if ((x.dividend > 0) & (x.pay_date.isna() | (x.pay_date < x.date))).any():
        raise ValueError("Cần ngày nhận cổ tức hợp lệ")
    if (x.open_capacity % 1 != 0).any() or ((x.volume == 0) & (x.open_capacity > 0)).any():
        raise ValueError("Khối lượng mở cửa không hợp lệ")
    if not proxy and (x.open_capacity > x.volume).any():
        raise ValueError("Khối lượng mở cửa lớn hơn cả phiên")
    return x.sort_values(KEY).reset_index(drop=True)


def prepare(raw: pd.DataFrame, horizons: list[int], min_value: float, *, proxy: bool = False) -> tuple:
    x = validate(raw, proxy=proxy)
    index = x.drop_duplicates("date").set_index("date")[["vnindex", "vn30"]]
    prices = {}
    for sym, g in x.groupby("symbol"):
        # Forward adjustment only: future actions cannot rewrite historical price levels.
        bars = g[["date", *PRICES, "volume"]].copy()
        factor = (g.split + g.dividend / 1000 / g.close).cumprod()
        bars[PRICES] = bars[PRICES].mul(factor, axis=0)
        bars["volume"] = bars.volume / factor
        prices[str(sym)] = bars[bars.volume > 0].reset_index(drop=True)
    if not prices or all(g.empty for g in prices.values()):
        raise ValueError("Không có phiên giao dịch")
    market = index[["vnindex"]].rename(columns={"vnindex": "close"}).reset_index()
    f = build_features(prices, market, 5, 0.02)
    # Breadth must use constituents eligible on each day, not future members.
    flags = f[KEY + ["close_ma20"]].merge(x[KEY + ["eligible"]], on=KEY)
    flags = flags[flags.eligible == 1]
    breadth = (flags.close_ma20 > 0).groupby(flags.date).mean()
    f["breadth_ma20"] = f.date.map(breadth)
    f = f.merge(compute_factors(prices, pd.DatetimeIndex(index.index)), on=KEY, validate="1:1")
    extra = [c for c in SLOW if c in x]
    if extra:
        if "published" not in x:
            raise ValueError("Cần ngày công bố published cho yếu tố cơ bản")
        pub = pd.to_datetime(x.published)
        x.loc[pub.isna() | (pub >= x.date) | ((x.date - pub).dt.days > 200), extra] = np.nan
    f = f.merge(x[[*KEY, "eligible", "close", *extra]].rename(columns={"close": "raw_close"}), on=KEY)
    f["low_price"] = -np.log(f.raw_close)
    f = f[(f.eligible == 1) & (f.avg_value20 >= min_value) & (f.listed_sessions >= 60)].reset_index(drop=True)
    if f.empty:
        raise ValueError("Không còn mã đủ điều kiện")
    # Use the opening price to reinvest dividends for the open-to-open labels.
    # Do not let the exit session's closing price affect a label that matured at the open.
    for sym, g in x.groupby("symbol"):
        traded = g.volume > 0
        scale = (g.split + g.dividend / 1000 / g.open).cumprod()
        prices[str(sym)]["open"] = (g.open * scale)[traded].to_numpy()
    panel = load_panel(prices, pd.DatetimeIndex(index.index))
    for h in horizons:
        f[f"ret_fwd_{h}"] = forward_returns(panel, f, h)["open_to_open"]
    return f, x, index


def demo() -> pd.DataFrame:
    """Deterministic smoke test, no downloaded quotes."""
    rng = np.random.default_rng(3012)
    dates = pd.bdate_range("2020-01-01", periods=650)
    market = rng.normal(0.0004, 0.006, len(dates))
    idx = 1000 * np.exp(market.cumsum())
    rows = []
    for j in range(16):
        close = (7 + j) * np.exp((market + rng.normal(0, 0.012, len(dates))).cumsum())
        prev = np.r_[close[0], close[:-1]]
        op = prev * (1 + rng.normal(0, 0.004, len(dates)))
        q = np.arange(len(dates)) // 60
        rows.append(
            pd.DataFrame(
                dict(
                    date=dates,
                    symbol=f"SIM{j:02}",
                    open=op,
                    close=close,
                    low=np.minimum(op, close) * 0.995,
                    high=np.maximum(op, close) * 1.005,
                    volume=500000,
                    vnindex=idx,
                    vn30=idx,
                    eligible=1,
                    reference=prev,
                    split=1.0,
                    dividend=0.0,
                    pay_date=pd.NaT,
                    open_capacity=10000,
                    published=dates[q * 60] - pd.Timedelta(days=1),
                    ep=rng.normal(0.06, 0.02, 12)[q],
                    sue=rng.normal(size=12)[q],
                    ni_yoy_eq=rng.normal(size=12)[q],
                )
            )
        )
    return pd.concat(rows, ignore_index=True)


def cached(settings: dict) -> pd.DataFrame:
    """Explicitly approximate adapter to existing adjusted history, with no paper-state writes."""
    from src.research.run import load_inputs

    inp = load_inputs(settings)
    return adapt_history(inp)


def adapt_history(inp: dict) -> pd.DataFrame:
    if "target" not in inp:
        raise ValueError("Thiếu VN30 trong data/raw")
    index = inp["index"].set_index("date").close.rename("vnindex")
    target = inp["target"].set_index("date").close.rename("vn30")
    parts = []
    for symbol, frame in inp["prices"].items():
        f = frame.sort_values("date").copy()
        f["reference"] = f.close.shift().fillna(f.open)
        # The legacy feed has no auction sizes. Label runs PROXY and cap at prior liquidity.
        size = f.volume.shift().rolling(20).mean().fillna(0)
        f["open_capacity"] = (size * 0.01).astype(int).where(f.volume > 0, 0)
        extremes = f[PRICES]
        f["high"] = extremes.max(axis=1)
        f["low"] = extremes.min(axis=1)
        parts.append(f.assign(symbol=symbol, split=1.0, dividend=0.0, pay_date=pd.NaT, eligible=f.get("eligible", 1)))
    out = pd.concat(parts, ignore_index=True)
    out = out[out.date.isin(inp["calendar"])].join(index, on="date").join(target, on="date")
    return out
