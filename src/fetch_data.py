"""Fetch and validate real historical market data via yfinance (cached to CSV)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json

import pandas as pd
import yfinance as yf

from src.config import (
    BENCHMARK_TICKER,
    DATA_DIR,
    FETCH_META_JSON,
    LOOKBACK_YEARS,
    PORTFOLIO,
    PRICES_CSV,
    VOLUMES_CSV,
)


def fetch_market_data(years: int = LOOKBACK_YEARS) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    end_dt = datetime.now(timezone.utc).date()
    start_dt = end_dt - timedelta(days=int(years * 365.25))

    tickers = list(PORTFOLIO.keys()) + [BENCHMARK_TICKER]
    raw = yf.download(
        tickers=tickers,
        start=start_dt.isoformat(),
        end=end_dt.isoformat(),
        auto_adjust=True,
        progress=False,
        group_by="column",
    )
    if raw.empty:
        raise RuntimeError("yfinance returned empty market data.")

    close = raw["Close"].copy() if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]].copy()
    volume = raw["Volume"].copy() if isinstance(raw.columns, pd.MultiIndex) else raw[["Volume"]].copy()

    close.index = pd.to_datetime(close.index).tz_localize(None)
    volume.index = pd.to_datetime(volume.index).tz_localize(None)

    # Align on equity trading days where benchmark or majority of NSE names traded
    nse_tickers = [t for t in PORTFOLIO if t.endswith(".NS")]
    active_days = close[nse_tickers].notna().sum(axis=1) >= max(1, len(nse_tickers) - 2)
    close = close.loc[active_days].ffill().bfill()
    volume = volume.loc[active_days].fillna(0.0)

    # Sanity checks: keep only positive prices
    missing_tickers = [t for t in tickers if t not in close.columns or close[t].isna().all()]
    if missing_tickers:
        raise RuntimeError(f"Missing required market tickers: {missing_tickers}")

    close = close[tickers]
    volume = volume[tickers]
    close.index.name = "date"
    volume.index.name = "date"

    close.to_csv(PRICES_CSV)
    volume.to_csv(VOLUMES_CSV)

    meta = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "start_date": close.index.min().strftime("%Y-%m-%d"),
        "end_date": close.index.max().strftime("%Y-%m-%d"),
        "trading_days": int(len(close)),
        "tickers": tickers,
    }
    FETCH_META_JSON.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return close, volume, meta


if __name__ == "__main__":
    prices, volumes, metadata = fetch_market_data()
    print(json.dumps(metadata, indent=2))
    print(f"Prices shape: {prices.shape}, Volumes shape: {volumes.shape}")
