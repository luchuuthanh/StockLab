"""Isolated adapter for the existing CV03 research engine."""
import pandas as pd
from research.cv03_wave_alerts import alerts

def daily_events(bars):
    required = ["date", "open", "high", "low", "close", "volume"]
    missing = set(required) - set(bars.columns)
    if missing:
        raise ValueError(f"Missing OHLCV fields: {sorted(missing)}")
    daily = bars[required].copy()
    daily["date"] = pd.to_datetime(daily["date"])
    daily = daily.set_index("date").sort_index()
    return alerts(daily)
