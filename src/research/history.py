"""Approximate HOSE membership using only completed quarters, including former listings."""

from pathlib import Path

import pandas as pd

from src.data.former import quarter_labels
from src.research.lab_data import adapt_history


def prior_hose(frame: pd.DataFrame) -> pd.Series:
    labels = quarter_labels(frame)
    if labels.empty:
        return pd.Series(False, index=frame.index)
    quarters = frame.date.dt.to_period("Q")
    prior = labels.astype("string").reindex(pd.period_range(quarters.min(), quarters.max(), freq="Q")).ffill().shift()
    return quarters.map(prior).eq("HOSE").fillna(False).astype(bool)


def history(root: Path, cutoff: str) -> pd.DataFrame:
    def read(path):
        df = pd.read_parquet(path)
        return df.loc[df.date <= pd.Timestamp(cutoff)].sort_values("date").reset_index(drop=True)

    raw = root / "raw"
    market, target = read(raw / "VNINDEX.parquet"), read(raw / "VN30.parquet")
    dates = pd.DatetimeIndex(market.date).intersection(target.date)
    current = set(pd.read_parquet(root / "universe.parquet").symbol)
    former = root / "raw_former"
    if not any(former.glob("*.parquet")):
        raise FileNotFoundError(former)
    files = {p.stem: p for p in sorted(former.glob("*.parquet"))}
    files.update({p.stem: p for p in sorted(raw.glob("*.parquet")) if p.stem in current})
    prices = {}
    for sym, path in files.items():
        df = read(path)
        df = df[df.date.isin(dates)].copy()
        if df.empty:
            continue
        df["eligible"] = prior_hose(df)
        if df.eligible.any():
            prices[sym] = df
    return adapt_history(dict(index=market, target=target, calendar=dates, prices=prices))


def enrich(frame: pd.DataFrame, bars: pd.DataFrame, root: Path) -> pd.DataFrame:
    """Align filings after publication and lag flows one traded session."""
    from src.research.flow_factors import symbol_flow_factors
    from src.research.fundamental_factors import symbol_fund_factors
    from src.research.lab_data import KEY, SLOW

    dates = frame.groupby("symbol").date
    parts = []
    for key, price in bars.groupby("symbol"):
        sym = str(key)
        path = root / "flows" / f"{sym}.parquet"
        if sym not in dates.groups or not path.exists():
            continue
        flow = pd.read_parquet(path)
        flow = flow[flow.date <= frame.date.max()]
        factors = symbol_flow_factors(price, flow).set_index("date")[["fnet_20", "order_imb_5"]].shift().reset_index()
        path = root / "fundamentals" / f"{sym}.parquet"
        if path.exists():
            fund = pd.read_parquet(path)
            fund = fund[fund.public_date < frame.date.max()]
            if not fund.empty:
                q = symbol_fund_factors(dates.get_group(sym), fund, flow)
                factors = factors.merge(q[["date", *SLOW]], on="date", how="left", validate="1:1")
        parts.append(factors.assign(symbol=sym))
    if not parts:
        raise ValueError("Không có dữ liệu dòng tiền phù hợp")
    return frame.merge(pd.concat(parts, ignore_index=True), on=KEY, how="left", validate="1:1")
