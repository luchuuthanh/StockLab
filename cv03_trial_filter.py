"""CV03 filter presentation: no changes to research engine."""
import pandas as pd

DAILY = {"cho_sma30", "gom_tich_luy", "canh_bao_song_lon", "song_duy_tri"}

def summarize(symbol, bars, events):
    dates = pd.to_datetime(bars["date"]).dt.strftime("%Y-%m-%d").tolist()
    if len(dates) < 31 or dates != sorted(set(dates)):
        raise ValueError("Insufficient or invalid D1 sessions")
    positions = {day:i for i,day in enumerate(dates)}
    latest = dates[-1]
    grouped = {}
    for event in sorted(events, key=lambda e:e["time"]):
        if event["time"] not in positions:
            raise ValueError("Event outside D1 history")
        grouped.setdefault(event["kind"], []).append(event["time"])
    rows = []
    for kind, days in grouped.items():
        last = days[-1]
        start = last
        if kind in DAILY:
            for day in reversed(sorted(set(days))[:-1]):
                if positions[day] != positions[start]-1:
                    break
                start = day
        active = kind in DAILY and last == latest
        if kind == "reentry_note":
            active = last > max(grouped.get("reentry_end", [""]) + grouped.get("continuation", []) + grouped.get("confirmed_wave_end", []), default="")
        if kind == "continuation_pending":
            active = last == latest
        rows.append({"Mã":symbol,"Tín hiệu":kind,"Ngày tín hiệu":last,
                     "Ngày dữ liệu":latest,"Mới":last == latest,
                     "Đang hiệu lực":active,"Số phiên":positions[latest]-positions[start]+1})
    return rows
