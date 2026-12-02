"""Display-only CV03 notes derived from already-confirmed daily results."""


# The two BMP cases approved for this handover, with their prior Engine notes.
BMP_CASES = (
    ("2023-12-19", "2023-12-14", "tai_gom"),
    ("2024-01-31", "2024-01-26", "reentry_note"),
)


def chart_notes(symbol, features, analysis):
    days = features["date"].tolist()
    symbol = symbol.strip().upper()
    if symbol == "BMP":
        return bmp_notes(features, analysis["events"], days)
    if symbol != "CTG":
        return []

    sessions = {day: index for index, day in enumerate(days)}
    windows = {}
    for row in analysis["watch"]:
        windows.setdefault(row["date"], set()).add(row["N"])

    notes = {}
    for event in analysis["events"]:
        if event["kind"] != "continuation" or event["detail"]["age"] != 4:
            continue
        confirmed_day = event["time"]
        active_windows = windows.get(confirmed_day, set())
        start = sessions[confirmed_day]
        for offset, day in enumerate(days[start : start + 3]):
            if active_windows & windows.get(day, set()):
                age = offset + 4
                notes[day, age] = {
                    "date": day,
                    "text": f"Theo dõi vượt đỉnh N+{age}",
                }
    return [notes[key] for key in sorted(notes)]


def bmp_notes(features, events, days):
    sessions = {day: index for index, day in enumerate(days)}
    emitted = {(event["time"], event["kind"]) for event in events}
    notes = []
    for anchor, prior_day, prior_kind in BMP_CASES:
        if (prior_day, prior_kind) not in emitted or (anchor, "song_dieu_chinh") not in emitted:
            continue
        start = sessions[anchor]
        for bar in features.iloc[start + 1 : start + 3].itertuples(index=False):
            if bar.macd > 0 and bar.sma30 * 0.99 <= bar.ema7 <= bar.sma30 * 1.01:
                notes.append({"date": bar.date, "text": "Gom tiếp", "N": anchor})
                break
    return notes
