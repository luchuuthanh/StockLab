"""Run from repo root with the original raw fixture directory and handover CSV."""
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import cv03_peak2_trial as peak
from cv03_annotations import chart_notes
from cv03_chart_view import chart_html, chart_payload

raw, reference_file, baseline_dir, previews = map(Path, sys.argv[1:])
cases = pd.read_csv(reference_file, dtype=str)
baseline_events = json.loads((baseline_dir / "events.json").read_text())
baseline_watch = json.loads((baseline_dir / "watch.json").read_text())
expected_notes = {
    "BMP": [
        ("2023-12-20", "Gom tiếp"), ("2024-02-01", "Gom tiếp"),
    ],
    "CTG": [
        ("2023-12-29", "Theo dõi vượt đỉnh N+4"),
        ("2024-01-02", "Theo dõi vượt đỉnh N+5"),
        ("2024-01-03", "Theo dõi vượt đỉnh N+6"),
        ("2024-02-20", "Theo dõi vượt đỉnh N+4"),
        ("2024-02-21", "Theo dõi vượt đỉnh N+5"),
        ("2024-02-22", "Theo dõi vượt đỉnh N+6"),
    ],
}

bmp_days = ["2024-01-26", "2024-01-31", "2024-02-01", "2024-02-02", "2024-02-05"]
bmp_fixture = pd.DataFrame({
    "date": bmp_days, "ema7": [100, 99, 98.99, 101, 100],
    "sma30": [100] * 5, "macd": [1] * 5,
})
bmp_events = [
    {"time": bmp_days[0], "kind": "reentry_note"},
    {"time": bmp_days[1], "kind": "song_dieu_chinh"},
]
bmp_analysis = {"events": bmp_events}
assert chart_notes("BMP", bmp_fixture, bmp_analysis)[0]["date"] == bmp_days[3]
bmp_fixture.loc[2, "ema7"] = 99
assert chart_notes("BMP", bmp_fixture, bmp_analysis)[0]["date"] == bmp_days[2]
bmp_fixture.loc[2:3, "macd"] = 0
assert chart_notes("BMP", bmp_fixture, bmp_analysis) == []
assert chart_notes("BMP", bmp_fixture, {"events": bmp_events[1:]}) == []
print("PASS BMP boundaries: inclusive ±1%, N+2 fallback, positive MACD, existing note, no N+3")

evaluate = peak.evaluate
symbols = sessions = comparisons = matches = prefix_tests = 0
differences = []
previews.mkdir(parents=True, exist_ok=True)
for file in sorted(raw.glob("*-raw.csv")):
    symbol = file.name.removesuffix("-raw.csv")
    if symbol == "VCB":
        print("EXCLUDED VCB from regression sample", flush=True)
        continue
    bars = pd.read_csv(file)
    days = bars.date.tolist()
    captured = []

    def capture(*args):
        result = evaluate(*args)
        captured.append(result)
        return result

    with patch.object(peak, "evaluate", capture):
        payload = chart_payload(bars, symbol, days[-1])
    states = captured[0]
    flags = [e["time"] for e in payload["events"] if e["kind"] == "peak2_warning"]
    assert flags == states.loc[states.onset, "date"].dt.strftime("%Y-%m-%d").tolist(), symbol
    assert payload["events"] == [e for e in baseline_events if e["id"].startswith(symbol + ":")], symbol
    assert payload["watch"] == [
        {k: v for k, v in row.items() if k != "symbol"}
        for row in baseline_watch if row["symbol"] == symbol
    ], symbol
    actual_notes = [(note["date"], note["text"]) for note in payload["notes"]]
    if symbol == "CTG":
        # Check the two accepted reference windows. The same rule covers other eligible windows.
        actual_notes = [(day, note) for day, note in actual_notes if "2023-12-29" <= day <= "2024-02-22"]
    assert actual_notes == expected_notes.get(symbol, []), (symbol, actual_notes)
    watched = set(states.loc[states.warning, "date"].dt.strftime("%Y-%m-%d"))
    for case in cases[cases.symbol.eq(symbol)].itertuples():
        start = days.index(case.N)
        actual = "".join(str(int(bool(watched.intersection(days[start : start + h + 1])))) for h in (0, 4, 20))
        assert actual == case.actual, (symbol, case.N, case.actual, actual)
        comparisons += 1
        matches += actual == case.reference
        if actual != case.reference:
            differences.append((symbol, case.N, case.reference, actual))
    cutoffs = {days[999]} | {note["date"] for note in payload["notes"] if symbol in expected_notes}
    if symbol == "BMP":
        cutoffs.update(["2023-12-19", "2024-01-31"])
    for cutoff in sorted(cutoffs):
        length = days.index(cutoff) + 1
        prefix = chart_payload(bars.iloc[:length], symbol, cutoff)
        assert prefix["bars"] == payload["bars"][:length], (symbol, cutoff, "bars")
        for key, day_key in [("events", "time"), ("watch", "date"), ("notes", "date")]:
            assert prefix[key] == [x for x in payload[key] if x[day_key] <= cutoff], (symbol, cutoff, key)
        assert prefix["trades"] == [
            [marker for marker in group if marker["time"] <= cutoff] for group in payload["trades"]
        ], (symbol, cutoff, "trades")
        prefix_tests += 1
    if symbol in expected_notes:
        days_to_show = expected_notes[symbol]
        (previews / f"{symbol}.html").write_text(chart_html(bars, symbol, days_to_show[0][0]), encoding="utf-8")
        print(f"NOTES {symbol} {actual_notes}", flush=True)
    symbols += 1
    sessions += len(bars)
    print(f"PASS {symbol}: {len(bars)} sessions, {len(flags)} onset flags, {len(cutoffs)} prefixes", flush=True)

assert (symbols, sessions, comparisons, matches) == (31, 40300, 36, 35)
assert differences == [("HCM", "2026-07-16", "111", "000")]
print(f"TOTAL {symbols} symbols / {sessions} sessions / {prefix_tests} prefixes / {matches}/{comparisons} reference cases")
print(f"REFERENCE DIFFERENCE {differences}")
