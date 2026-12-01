"""Trial scan entrypoint; no scheduling or main writes."""
from cv03_trial_history import save_session
from cv03_trial_filter import summarize
from cv03_trial_engine import chart_events
import pandas as pd

def scan_session(session, symbols, fetch, root):
    records, errors = {}, {}
    universe = sorted(set(symbols))
    for symbol in universe:
        try:
            bars = fetch(symbol).copy()
            bars["date"] = pd.to_datetime(bars["date"])
            bars = bars[bars["date"].dt.strftime("%Y-%m-%d") <= session].sort_values("date")
            if bars.empty or bars["date"].iloc[-1].strftime("%Y-%m-%d") != session:
                raise ValueError("Missing requested session")
            records[symbol] = summarize(symbol, bars, chart_events(bars, symbol))
        except Exception as exc:
            errors[symbol] = str(exc)
    if not records:
        raise RuntimeError("No successful symbols; refusing to publish")
    return save_session(root, session, records, errors, universe)
