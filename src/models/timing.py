"""Hướng A: chọn thời điểm thị trường — mỗi ngày trả lời "nên có tiền trong thị trường hay đứng ngoài".

Khi "vào": mua ETF settings.timing.vehicle (mô phỏng VN30); khi "ra": giữ tiền.

Dữ liệu: mỗi phiên một dòng gồm đặc trưng của VN-Index và đặc trưng liên mã (độ rộng thị trường,
tỉ lệ mã vượt đỉnh, tăng trần, giảm sàn, dòng tiền chung), chỉ dùng dữ liệu đến hết ngày t.
Nhãn: target (VN30) tăng sau `horizon` phiên, tính từ mở cửa t+1 đến mở cửa t+1+horizon.

So sánh, báo cáo MỌI biến thể (không chọn cái đẹp nhất):
- Mua và giữ.
- Quy tắc đơn giản trên target: close > MA50/MA100/MA200, MA20 > MA50; độ rộng thị trường > 50%.
- Hồi quy logistic walk-forward (train 3 năm, test 6 tháng, khoảng đệm horizon+1 phiên), vài mức C và horizon.
  Mỗi phiên chỉ có một dòng (khoảng 2.000 dòng, nhãn 20 phiên chồng lấn), nên dùng mô hình đơn giản.

Mô phỏng: simulate() của Giai đoạn 2 (tín hiệu ngày t → khớp mở cửa t+1, giữ tối thiểu 2 phiên,
phí hai chiều, thuế bán), coi target như một ETF có cùng phí.

Chạy: python -m src.models.timing
Đầu ra: reports/timing.json và tín hiệu hôm nay.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.backtest.run import metrics, simulate
from src.config import get_path, get_settings
from src.features.build import add_indicators, clean_ohlc
from src.models.train import walk_forward_splits
from src.utils.logging import get_logger

log = get_logger(__name__)

INDEX_COLS = ["ret_5", "ret_20", "close_ma20", "close_ma50", "ma20_ma50", "rsi14", "macd_hist",
              "volatility20", "volume_ratio20"]
CROSS_COLS = ["breadth_ma20", "breadth_ma50", "new_high20_share", "limit_up_share", "limit_down_share",
              "median_value_ratio20", "median_ret_5"]
MARKET_FEATURES = [f"idx_{c}" for c in INDEX_COLS] + CROSS_COLS
C_GRID = [0.01, 0.1, 1.0]
HORIZONS = [10, 20]


def market_features(features: pd.DataFrame, index_df: pd.DataFrame) -> pd.DataFrame:
    """Một dòng mỗi phiên, index = date. Đặc trưng ngày t chỉ dùng dữ liệu đến hết ngày t."""
    idx = add_indicators(clean_ohlc(index_df.sort_values("date").reset_index(drop=True)))
    idx = idx.set_index("date")[INDEX_COLS].add_prefix("idx_")
    g = features.groupby("date")
    cross = pd.DataFrame({
        "breadth_ma20": g["close_ma20"].apply(lambda s: (s > 0).mean()),
        "breadth_ma50": g["close_ma50"].apply(lambda s: (s > 0).mean()),
        "new_high20_share": g["breakout20"].apply(lambda s: (s > 0).mean()),
        "limit_up_share": g["limit_up_streak"].apply(lambda s: (s >= 1).mean()),
        "limit_down_share": g["limit_down_streak"].apply(lambda s: (s >= 1).mean()),
        "median_value_ratio20": g["value_ratio20"].median(),
        "median_ret_5": g["ret_5"].median(),
    })
    out = idx.join(cross, how="inner").replace([np.inf, -np.inf], np.nan)
    return out.dropna()


def add_label(market: pd.DataFrame, target: pd.DataFrame, horizon: int) -> pd.Series:
    """target tăng sau horizon phiên: open[t+1+horizon] / open[t+1] - 1 > 0, theo lịch của target."""
    opens = target.set_index("date")["open"]
    fwd = opens.shift(-(horizon + 1)) / opens.shift(-1) - 1
    fwd = fwd.reindex(market.index)
    return (fwd > 0).astype(float).where(fwd.notna())


def rule_signals(target: pd.DataFrame, market: pd.DataFrame) -> dict[str, pd.Series]:
    close = target.set_index("date")["close"]
    ma = {n: close.rolling(n).mean() for n in [20, 50, 100, 200]}
    return {
        "Giá > MA50": (close > ma[50]).astype(int),
        "Giá > MA100": (close > ma[100]).astype(int),
        "Giá > MA200": (close > ma[200]).astype(int),
        "MA20 > MA50": (ma[20] > ma[50]).astype(int),
        "Độ rộng > 50%": (market["breadth_ma20"] > 0.5).astype(int),
    }


def walk_forward_probs(market: pd.DataFrame, label: pd.Series, validation: dict, gap: int,
                       c: float) -> pd.Series:
    """Xác suất out-of-sample của hồi quy logistic, index = date."""
    data = market.assign(label=label).reset_index()
    probs = pd.Series(np.nan, index=data.index)
    for train_idx, test_idx in walk_forward_splits(data["date"], validation["train_years"],
                                                   validation["test_months"], validation["step_months"], gap):
        train = data.loc[train_idx].dropna(subset=["label"])
        if train["label"].nunique() < 2:
            continue
        model = make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=1000))
        model.fit(train[MARKET_FEATURES], train["label"])
        probs.loc[test_idx] = model.predict_proba(data.loc[test_idx, MARKET_FEATURES])[:, 1]
    return pd.Series(probs.to_numpy(), index=data["date"]).dropna()


def evaluate(prices: pd.DataFrame, signals: pd.Series, costs: dict, start, end) -> dict:
    prices = prices[(prices["date"] >= start) & (prices["date"] <= end)]
    sig = signals.reindex(pd.DatetimeIndex(prices["date"])).fillna(0)
    equity, trades = simulate(prices, sig, costs)
    m = metrics(equity, trades)
    last = equity.groupby(equity.index.year).last()
    prev = pd.concat([pd.Series([1.0], index=[last.index[0] - 1]), last]).shift(1).iloc[1:]
    return {**m, "exposure": float(sig.mean()),
            "yearly": {str(y): float(last[y] / prev[y] - 1) for y in last.index}}


def run(features: pd.DataFrame, index_df: pd.DataFrame, target: pd.DataFrame, vehicle: pd.DataFrame | None,
        settings: dict) -> dict:
    end = features["date"].max()
    target = target[target["date"] <= end]
    market = market_features(features, index_df)
    costs = settings["costs"]
    thr = settings["timing"]["prob_threshold"]

    signals = {"Mua và giữ": pd.Series(1, index=pd.DatetimeIndex(target["date"]))}
    signals.update(rule_signals(target, market))
    model_probs = {}
    for h in HORIZONS:
        label = add_label(market, target, h)
        for c in C_GRID:
            probs = walk_forward_probs(market, label, settings["validation"], gap=h + 1, c=c)
            name = f"Logistic {h} phiên, C={c}"
            model_probs[name] = probs
            signals[name] = (probs >= thr).astype(int)

    oos_start = min(p.index.min() for p in model_probs.values())
    periods = {"full": (market.index.min(), end), "oos": (oos_start, end)}
    if vehicle is not None and not vehicle.empty:
        periods["vehicle"] = (max(vehicle["date"].min(), oos_start), end)

    results = {}
    for name, sig in signals.items():
        is_model = name.startswith("Logistic")
        res = {}
        for period, (a, b) in periods.items():
            if is_model and period == "full":
                continue
            res[period] = evaluate(target, sig, costs, a, b)
            if period == "vehicle":
                res["vehicle_etf"] = evaluate(vehicle[vehicle["date"] <= end], sig, costs, a, b)
        results[name] = res
    return {"periods": {k: [f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}"] for k, (a, b) in periods.items()},
            "results": results, "market": market, "model_probs": model_probs}


def today_signal(market: pd.DataFrame, target: pd.DataFrame, settings: dict, horizon: int, c: float) -> dict:
    """Train trên train_years năm gần nhất có nhãn, dự đoán phiên mới nhất."""
    label = add_label(market, target, horizon)
    last = market.index.max()
    start = last - pd.DateOffset(years=settings["validation"]["train_years"])
    train = market.assign(label=label).loc[start:].dropna(subset=["label"])
    model = make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=1000))
    model.fit(train[MARKET_FEATURES], train["label"])
    prob = float(model.predict_proba(market.loc[[last], MARKET_FEATURES])[:, 1][0])
    return {"date": f"{last:%Y-%m-%d}", "prob": prob, "in_market": prob >= settings["timing"]["prob_threshold"]}


def _row(name: str, m: dict) -> str:
    return (f"{name:<26}{m['total_return']:>9.1%}{m['cagr']:>8.1%}{m['max_drawdown']:>8.1%}"
            f"{m['sharpe']:>8.2f}{m['n_trades']:>6}{m['exposure']:>8.0%}")


def _print(report: dict) -> None:
    head = f"{'':<26}{'Tổng':>9}{'CAGR':>8}{'MaxDD':>8}{'Sharpe':>8}{'Lệnh':>6}{'Trong TT':>8}"
    titles = {"full": "Toàn giai đoạn (chỉ quy tắc, không cần train)",
              "oos": "Giai đoạn ngoài mẫu của mô hình", "vehicle": "Giai đoạn có ETF"}
    for period, (a, b) in report["periods"].items():
        print(f"\n{titles[period]}: {a} → {b}, đo trên {report['target']}")
        print(head)
        for name, res in report["results"].items():
            if period in res:
                print(_row(name, res[period]))
        if period == "vehicle":
            print(f"\nCùng giai đoạn, đo trên ETF {report['vehicle']} (giá thật của quỹ):")
            print(head)
            for name, res in report["results"].items():
                if "vehicle_etf" in res:
                    print(_row(name, res["vehicle_etf"]))
    print("\nTrong TT: tỉ lệ phiên có tiền trong thị trường. Lệnh: số lần vào-ra. Có phí và thuế như cổ phiếu.")
    print("\nTín hiệu phiên mới nhất:")
    for name, t in report["today"].items():
        print(f"  {name}: {'VÀO thị trường' if t['in_market'] else 'ĐỨNG NGOÀI'}"
              + (f" (xác suất {t['prob']:.2f})" if t.get("prob") is not None else ""))


def main() -> None:
    s = get_settings()
    raw = get_path("raw")
    tcfg = s["timing"]
    features = pd.read_parquet(get_path("processed") / "features.parquet")
    index_df = pd.read_parquet(raw / f"{s['market']['index']}.parquet")
    target = pd.read_parquet(raw / f"{tcfg['target']}.parquet")
    vehicle_path = raw / f"{tcfg['vehicle']}.parquet"
    vehicle = pd.read_parquet(vehicle_path) if vehicle_path.exists() else None
    if vehicle is None:
        log.warning("Chưa có dữ liệu %s. Chạy: python -m src.data.fetch --symbols %s", tcfg["vehicle"], tcfg["vehicle"])

    out = run(features, index_df, target, vehicle, s)
    market = out.pop("market")
    out.pop("model_probs")
    end = features["date"].max()
    target_cut = target[target["date"] <= end]
    today = {name: {"in_market": bool(sig.iloc[-1])}
             for name, sig in rule_signals(target_cut, market).items()}
    today[f"Logistic {tcfg['horizon']} phiên, C=0.1"] = today_signal(market, target_cut, s, tcfg["horizon"], 0.1)

    report = {"generated_at": pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds"),
              "target": tcfg["target"], "vehicle": tcfg["vehicle"], "costs": s["costs"],
              "prob_threshold": tcfg["prob_threshold"], **out, "today": today}
    _print(report)
    path = get_path("reports") / "timing.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    log.info("Đã ghi %s", path)


if __name__ == "__main__":
    main()
