"""Dedicated D1 chart. Only the presentation uses SAR and the legacy trade markers."""
import json
from pathlib import Path

import pandas as pd
from cv03_annotations import chart_notes
from cv03_trial_engine import chart_analysis, features
from lightweight_chart import (
    calculate_stochastic_trial, early_trade_markers, ichimoku_spans,
    rejected_heikin_ashi_dates, signal_set_four_events, stochastic_trade_markers,
)


def parabolic_sar(bars):
    values = [None] * len(bars)
    if len(bars) < 2:
        return values
    high, low = bars.high.tolist(), bars.low.tolist()
    rising = bars.close.iloc[1] >= bars.close.iloc[0]
    sar = min(low[:2]) if rising else max(high[:2])
    extreme = max(high[:2]) if rising else min(low[:2])
    acceleration = 0.02
    values[1] = sar
    for i in range(2, len(bars)):
        projected = sar + acceleration * (extreme - sar)
        sar = min(projected, *low[i-2:i]) if rising else max(projected, *high[i-2:i])
        if (rising and low[i] < sar) or (not rising and high[i] > sar):
            rising = not rising
            sar, extreme = extreme, high[i] if rising else low[i]
            acceleration = 0.02
        elif (rising and high[i] > extreme) or (not rising and low[i] < extreme):
            extreme = high[i] if rising else low[i]
            acceleration = min(0.2, acceleration + 0.02)
        values[i] = sar
    return values


def classified_markers(chart, markers):
    rejected = rejected_heikin_ashi_dates(chart, {m["time"] for m in markers if m["shape"]=="arrowUp"})
    fake = False
    result = []
    for m in markers:
        if m["shape"] == "arrowUp":
            fake = not m.get("direct70") and m["time"] in rejected
        result.append({**m, "text":m["text"] + (" giả" if fake else "")})
    return result


def chart_payload(bars, symbol, signal_day):
    bars = bars.copy()
    bars["date"] = pd.to_datetime(bars.date)
    bars = bars.sort_values("date").reset_index(drop=True)
    days = bars.date.dt.strftime("%Y-%m-%d").tolist()
    if signal_day not in days:
        raise ValueError(f"Thiếu nến phiên tín hiệu {signal_day}")
    analysis = chart_analysis(bars, symbol)
    f = features(bars.set_index("date")).reset_index()
    bars["EMA100"] = f.close.ewm(span=100, adjust=False, min_periods=100).mean()
    stoch = calculate_stochastic_trial(bars)
    for n in [4, 8]:
        stoch[f"EMA {n}"] = stoch["EMA 3"].ewm(span=n, adjust=False).mean().where(stoch["EMA 3"].notna())
    spans = ichimoku_spans(bars)
    four, _, _ = signal_set_four_events(bars, stoch, spans=spans)
    one = stochastic_trade_markers(stoch, bars.date)
    three = stochastic_trade_markers(stoch, bars.date, buy_threshold=32)
    trades = [one, classified_markers(bars, one), classified_markers(bars, three),
              four, early_trade_markers(bars, stoch, four)]
    f["ema100"] = bars.EMA100
    f["tenkan"], f["kijun"], a, b = spans
    f["spanA"], f["spanB"] = a.shift(26), b.shift(26)
    width = 2 * f.close.rolling(20).std(ddof=0)
    f["upper"], f["lower"] = f.sma20 + width, f.sma20 - width
    f["signal"] = f.macd.ewm(span=9, adjust=False).mean()
    f["hist"] = f.macd - f.signal
    f["sar"] = parabolic_sar(bars)
    f["mom10"], f["mom14"] = f.close.diff(10), f.close.diff(14)
    f["date"] = days
    return dict(symbol=symbol, initial=days.index(signal_day), bars=json.loads(f.to_json(orient="records")),
                trades=trades, notes=chart_notes(symbol, f, analysis), **analysis)


def chart_html(bars, symbol, signal_day):
    from plotly.offline import get_plotlyjs
    template = Path(__file__).with_name("cv03_chart_view.html").read_text(encoding="utf-8")
    payload = json.dumps(chart_payload(bars, symbol, signal_day), ensure_ascii=True, allow_nan=False)
    return template.replace("__PLOTLY__", get_plotlyjs()).replace("__PAYLOAD__",payload.replace("<","\\u003c"))
