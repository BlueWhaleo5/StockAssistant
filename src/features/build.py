"""Giai đoạn 2 và 2.5: tạo đặc trưng và nhãn.

Quy tắc bắt buộc: đặc trưng tại ngày t chỉ được dùng dữ liệu đến hết ngày t.
Nhãn (label) là thứ duy nhất được nhìn về tương lai.

Phiên mã không có giao dịch (KBS bỏ hẳn những ngày này) được điền theo lịch giao dịch
trước khi tính: giá = giá đóng cửa phiên trước, khối lượng = 0. Nhờ vậy cửa sổ "20 phiên"
là 20 phiên thật của thị trường, thanh khoản trung bình không bị phóng đại ở mã kém thanh
khoản, và nhãn "sau 5 phiên" không nhảy xa hơn 5 phiên. Phiên được điền không xuất ra bảng
vì hôm đó không mua bán được.

Chạy: python -m src.features.build
Đầu ra: data/processed/features.parquet (bảng dài: date, symbol, close, feature..., label)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import get_path, get_settings
from src.data.universe import load as load_universe
from src.utils.logging import get_logger

log = get_logger(__name__)

PRICE_UNIT = 1000      # giá lưu theo nghìn đồng
LIMIT_HIT = 0.065      # coi là chạm trần/sàn khi |ret_1| ≥ 6,5% và đóng cửa ở giá cao/thấp nhất (HOSE ±7%)
LISTED_CAP = 250       # tuổi niêm yết tính tối đa 250 phiên; mã có từ đầu dữ liệu coi như đã đủ
SEASONED_DAYS = 7      # mã có phiên đầu trong 7 ngày đầu của dữ liệu coi là niêm yết từ trước

FEATURES = [
    # Giai đoạn 2
    "ret_1", "ret_5", "ret_20",
    "close_ma20", "close_ma50", "ma20_ma50",
    "rsi14", "macd_hist",
    "volatility20", "volume_ratio20",
    "rel_ret_5",
    # Giai đoạn 2.5: đột biến, thanh khoản, thị trường
    "value_ratio20", "value_ratio60", "avg_value20",
    "breakout20", "breakout250",
    "limit_up_streak", "limit_down_streak", "gap",
    "listed_sessions",
    "index_close_ma50", "breadth_ma20",
]
INFO = ["close"]       # cột thông tin đi kèm, không phải đặc trưng cho mô hình


def clean_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    """Nới high/low để bao open/close (sửa lỗi nhỏ từ nguồn, xem Nhật ký quyết định)."""
    df = df.copy()
    prices = df[["open", "high", "low", "close"]]
    df["high"] = prices.max(axis=1)
    df["low"] = prices.min(axis=1)
    return df


def fill_sessions(df: pd.DataFrame, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Điền các phiên trong lịch mà mã không có dòng, từ phiên đầu đến phiên cuối của mã.

    Phiên được điền: open/high/low/close = close phiên trước, volume = 0. Cột traded = True
    chỉ ở dòng gốc có khối lượng dương. Lịch là hợp của lịch chỉ số và ngày của chính mã,
    nên không mất phiên nào của mã khi dữ liệu chỉ số thiếu ngày.
    """
    df = df.set_index("date")
    cal = calendar.union(df.index)
    cal = cal[(cal >= df.index.min()) & (cal <= df.index.max())]
    out = df.reindex(cal)
    out["traded"] = out["volume"].fillna(0) > 0
    close = out["close"].ffill()
    for col in ["open", "high", "low"]:
        out[col] = out[col].fillna(close)
    out["close"] = close
    out["volume"] = out["volume"].fillna(0)
    return out.rename_axis("date").reset_index()


def _rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """RSI kiểu Wilder. ewm(adjust=False) là đệ quy từ đầu chuỗi nên không nhìn về tương lai."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    return 100 - 100 / (1 + gain / loss)


def _macd_hist(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.Series:
    macd = (close.ewm(span=fast, adjust=False, min_periods=fast).mean()
            - close.ewm(span=slow, adjust=False, min_periods=slow).mean())
    return macd - macd.ewm(span=signal, adjust=False, min_periods=signal).mean()


def _streak(flag: pd.Series) -> pd.Series:
    """Số phiên liên tiếp flag đúng tính đến hôm nay (0 nếu hôm nay sai)."""
    flag = flag.fillna(False).astype(bool)
    return flag.astype(int).groupby((~flag).cumsum()).cumsum()


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Đặc trưng của một mã đã sắp xếp theo ngày (nên đã qua fill_sessions)."""
    df = df.copy()
    close = df["close"]
    df["ret_1"] = close.pct_change()
    df["ret_5"] = close.pct_change(5)
    df["ret_20"] = close.pct_change(20)

    ma20 = close.rolling(20).mean()
    ma50 = close.rolling(50).mean()
    df["close_ma20"] = close / ma20 - 1
    df["close_ma50"] = close / ma50 - 1
    df["ma20_ma50"] = ma20 / ma50 - 1

    df["rsi14"] = _rsi(close)
    df["macd_hist"] = _macd_hist(close) / close   # chia giá để so sánh được giữa các mã khi train chung
    df["volatility20"] = df["ret_1"].rolling(20).std()
    df["volume_ratio20"] = df["volume"] / df["volume"].rolling(20).mean()

    # Dòng tiền: so với trung bình các phiên TRƯỚC hôm nay, để đột biến hôm nay không tự làm loãng mốc.
    value = close * PRICE_UNIT * df["volume"]
    df["value_ratio20"] = value / value.shift(1).rolling(20).mean()
    df["value_ratio60"] = value / value.shift(1).rolling(60, min_periods=20).mean()
    df["avg_value20"] = value.rolling(20).mean()       # thanh khoản, đơn vị đồng

    # Đột phá: so với giá cao nhất của các phiên trước (không tính hôm nay).
    prev_high = df["high"].shift(1)
    df["breakout20"] = close / prev_high.rolling(20).max() - 1
    df["breakout250"] = close / prev_high.rolling(250, min_periods=50).max() - 1

    df["limit_up_streak"] = _streak((df["ret_1"] >= LIMIT_HIT) & (close >= df["high"]))
    df["limit_down_streak"] = _streak((df["ret_1"] <= -LIMIT_HIT) & (close <= df["low"]))
    df["gap"] = df["open"] / close.shift(1) - 1
    return df


def add_listed_sessions(df: pd.DataFrame, data_start: pd.Timestamp) -> pd.DataFrame:
    """Số phiên kể từ phiên đầu tiên có giá, tối đa LISTED_CAP.

    Mã có phiên đầu ngay từ đầu dữ liệu đã niêm yết từ trước nên được tính đủ LISTED_CAP.
    """
    df = df.copy()
    age = np.arange(1, len(df) + 1)
    if len(df) and df["date"].iloc[0] <= data_start + pd.Timedelta(days=SEASONED_DAYS):
        age = age + LISTED_CAP
    df["listed_sessions"] = np.minimum(age, LISTED_CAP)
    return df


def add_relative_to_index(df: pd.DataFrame, index_df: pd.DataFrame) -> pd.DataFrame:
    """rel_ret_5 = ret_5 của mã − ret_5 của VN-Index; index_close_ma50 = VN-Index / MA50 − 1."""
    close = index_df["close"]
    idx = index_df[["date"]].assign(index_ret_5=close.pct_change(5),
                                    index_close_ma50=close / close.rolling(50).mean() - 1)
    out = df.merge(idx, on="date", how="left")
    out["rel_ret_5"] = out["ret_5"] - out["index_ret_5"]
    return out.drop(columns="index_ret_5")


def add_breadth(frames: list[pd.DataFrame]) -> list[pd.DataFrame]:
    """breadth_ma20: tỉ lệ mã có giao dịch và close > MA20 trong cùng ngày (độ rộng thị trường)."""
    rows = pd.concat([f.loc[f["traded"] & f["close_ma20"].notna(), ["date", "close_ma20"]] for f in frames])
    breadth = (rows["close_ma20"] > 0).groupby(rows["date"]).mean().rename("breadth_ma20")
    return [f.merge(breadth, left_on="date", right_index=True, how="left") for f in frames]


def add_label(df: pd.DataFrame, horizon: int, threshold: float) -> pd.DataFrame:
    """label = 1 nếu open[t+1+horizon] / open[t+1] - 1 > threshold; NaN ở horizon+1 phiên cuối.

    Tín hiệu ngày t chỉ mua được ở giá mở cửa t+1 và bán ở giá mở cửa sau horizon phiên. Nhãn cũ
    (đóng cửa t → đóng cửa t+horizon) thưởng cho phần nhảy giá qua đêm không ai bắt được
    (xem kết luận Giai đoạn 2.5).
    """
    df = df.copy()
    fwd = df["open"].shift(-(horizon + 1)) / df["open"].shift(-1) - 1
    df["label"] = (fwd > threshold).astype("float64").where(fwd.notna())
    return df


def build_features(prices: dict[str, pd.DataFrame], index_df: pd.DataFrame,
                   horizon: int, threshold: float) -> pd.DataFrame:
    """Ghép mọi mã thành bảng dài.

    Chỉ giữ phiên có giao dịch thật và đủ dữ liệu cho mọi đặc trưng.
    """
    index_df = index_df.sort_values("date").reset_index(drop=True)
    calendar = pd.DatetimeIndex(index_df["date"])
    data_start = calendar.min()
    frames = []
    for symbol, df in prices.items():
        if df.empty:
            continue
        df = clean_ohlc(df.sort_values("date").reset_index(drop=True))
        df = fill_sessions(df, calendar)
        df = add_indicators(df)
        df = add_listed_sessions(df, data_start)
        df = add_relative_to_index(df, index_df)
        df = add_label(df, horizon, threshold)
        df.insert(1, "symbol", symbol)
        frames.append(df)
    if not frames:
        return pd.DataFrame(columns=["date", "symbol", *INFO, *FEATURES, "label"])

    parts = []
    for df in add_breadth(frames):
        df[FEATURES] = df[FEATURES].replace([np.inf, -np.inf], np.nan)   # chia cho 0 (mã ngừng giao dịch) ra inf
        keep = df["traded"] & df[FEATURES].notna().all(axis=1)
        parts.append(df.loc[keep, ["date", "symbol", *INFO, *FEATURES, "label"]])
    return pd.concat(parts).sort_values(["date", "symbol"]).reset_index(drop=True)


def stock_symbols(settings: dict) -> tuple[list[str], list[str]]:
    """(mã bắt buộc: nhóm đối chứng, mã tuỳ chọn: danh sách theo dõi)."""
    required = list(settings["market"]["symbols"])
    uni = load_universe()
    optional = sorted(set(uni["symbol"]) - set(required)) if uni is not None else []
    return required, optional


def main() -> None:
    s = get_settings()
    raw = get_path("raw")
    index = s["market"]["index"]
    required, optional = stock_symbols(s)
    missing = [sym for sym in [*required, index] if not (raw / f"{sym}.parquet").exists()]
    if missing:
        raise SystemExit(f"Thiếu dữ liệu {', '.join(missing)}. Chạy trước: python -m src.data.fetch")
    skipped = [sym for sym in optional if not (raw / f"{sym}.parquet").exists()]
    if skipped:
        log.warning("Bỏ qua %d mã chưa có dữ liệu: %s", len(skipped), ", ".join(skipped))

    symbols = required + [sym for sym in optional if sym not in skipped]
    prices = {sym: pd.read_parquet(raw / f"{sym}.parquet") for sym in symbols}
    index_df = pd.read_parquet(raw / f"{index}.parquet")
    features = build_features(prices, index_df, s["target"]["horizon_days"], s["target"]["threshold"])

    out = get_path("processed") / "features.parquet"
    features.to_parquet(out, index=False)
    labelled = features["label"].dropna()
    log.info("Đã ghi %d dòng (%d mã, %s → %s) vào %s", len(features), features["symbol"].nunique(),
             f"{features['date'].min():%Y-%m-%d}", f"{features['date'].max():%Y-%m-%d}", out)
    log.info("Tỉ lệ nhãn 1: %.1f%% trên %d dòng có nhãn", labelled.mean() * 100, len(labelled))


if __name__ == "__main__":
    main()
