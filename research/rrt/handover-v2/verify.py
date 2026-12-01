"""Run from repo root: python research/rrt/handover-v2/verify.py EXTRACTED_HANDOVER RAW_DIR"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import cv03_peak2_trial as peak
from cv03_trial_engine import chart_analysis

hand, raw = map(Path, sys.argv[1:])
ref = pd.read_csv(hand / "CV03-37-verified-comparison.csv", dtype=str)
baseline = pd.read_csv(hand / "CV03-exact-engine.csv").set_index("symbol")
expected_windows = pd.read_csv(hand / "CV03-watch45.csv")
original = peak.evaluate
total, matches, windows, yellow, archive_matches = 0, 0, 0, 0, 0
totals = [0, 0, 0]
for symbol, saved in baseline.iterrows():
    bars = pd.read_csv(raw / f"{symbol}-raw.csv")
    assert len(bars) == 1300 and bars.date.is_unique and bars.date.is_monotonic_increasing
    captured = []
    def capture(*args):
        out = original(*args)
        captured.append(out)
        return out
    with patch.object(peak, "evaluate", capture):
        result = chart_analysis(bars, symbol)
    events, watch = result["events"], result["watch"]
    counts = Counter(e["kind"] for e in events)
    assert all(counts[k] == saved[k] for k in saved.index if k not in ("rows","events","duplicate_ids","peak2_warning"))
    assert len({e["id"] for e in events}) == len(events)
    flags = {e["time"] for e in events if e["kind"] == "peak2_warning"}
    states = captured[0]
    assert flags == set(states.loc[states.onset, "date"].dt.strftime("%Y-%m-%d"))
    warned = set(states.loc[states.warning, "date"].dt.strftime("%Y-%m-%d"))
    times = list(bars.date)
    for case in ref[ref.symbol.eq(symbol)].itertuples():
        i = times.index(case.N)
        actual = ''.join(str(int(bool(warned.intersection(times[i:i+h+1])))) for h in (0,4,20))
        totals = [x+int(y) for x,y in zip(totals,actual)]
        matches += actual == case.reference
        print("CASE",symbol,case.N,case.reference,actual)
        if actual != case.reference:
            ix = states.date.searchsorted(pd.Timestamp(case.N))
            print("NEIGHBOR",states.iloc[max(0,ix-1):ix+1][["date","peak1_date","event","warning"]].to_string(index=False))
    anchors = {r["N"] for r in watch}
    expected = set(expected_windows.loc[expected_windows.symbol.eq(symbol),"N"])
    archive_matches += len(expected & anchors)
    for r in watch:
        assert r["N"] < r["confirmed"] <= r["date"] and r["offset"] < 45
        assert not r["yellow"] or r["offset"] < 25 and r["support"] is not None
    # Fresh prefix through a confirmation checks the integration, including all overlapping windows.
    if watch:
        cutoff = watch[len(watch)//2]["confirmed"]
        prefix = chart_analysis(bars[bars.date<=cutoff], symbol)
        assert prefix["events"] == [e for e in events if e["time"] <= cutoff]
        assert prefix["watch"] == [r for r in watch if r["date"] <= cutoff]
    print("SYMBOL",symbol,len(events),len(flags),len(anchors),"archive hits",len(expected & anchors),"/",len(expected),flush=True)
    total += len(bars)
    windows += len(anchors)
    yellow += sum(r["yellow"] for r in watch)
print("TOTAL",total,"cases",matches,"/37",totals,"windows",windows,"yellow window-days",yellow,"archived anchors",archive_matches,"/81")
