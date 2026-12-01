"""Audit archived WATCH45 anchors against live peak state and real accumulation."""
from pathlib import Path
import sys
import pandas as pd
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import cv03_peak2_trial as peak
from cv03_trial_engine import chart_analysis, features
from cv03_watch45 import confirmed_windows

hand,raw=map(Path,sys.argv[1:])
cases=pd.read_csv(hand/"CV03-watch45.csv")
daily=pd.read_csv(hand/"CV03-watch45-daily.csv").fillna({"note":""})
historical=matched=partial=fast_notes=total=0
for symbol,group in cases.groupby("symbol"):
    bars=pd.read_csv(raw/f"{symbol}-raw.csv",parse_dates=["date"])
    archive=pd.read_csv(raw/f"{symbol}-peak2-watch.csv",parse_dates=["date"])
    f=features(bars.set_index("date")).reset_index()
    f["ema7_cross_down_sma30"]=f.ema7.lt(f.sma30)&f.ema7.shift().ge(f.sma30.shift())
    captured=[]
    original=peak.evaluate
    def capture(frame):
        captured.append(frame.copy())
        return original(frame)
    with patch.object(peak,"evaluate",capture):
        product=chart_analysis(bars,symbol)
    actual={r["N"] for r in product["watch"]}
    expected=set(group.N)
    for n in sorted(actual^expected):
        print("ANCHOR",symbol,n,"archived only" if n in expected else "current only")
    replay=confirmed_windows(f,archive,product["events"])
    assert {r["N"] for r in replay}==expected
    positive={e["time"] for e in product["events"] if e["kind"] in {"bat_dau_gom","tai_gom","gom_tich_luy","canh_bao_song_lon"}}
    for case in group.itertuples():
        w=[r for r in replay if r["N"]==case.N]
        observed=daily[(daily.symbol==symbol)&(daily.N==case.N)].set_index("date")
        hits=0
        fast=False
        breach=None
        highs=[]
        broke_out=False
        n=bars.index[bars.date.eq(pd.Timestamp(case.N))][0]
        confirm=w[0]["offset"]
        assert confirm in (1,2)
        for i,t in enumerate(observed.itertuples()):
            notes=[v for v in t.note.split('; ') if v and v!='Đã tăng giá sau khi gom']
            if 'Vào vùng bán tháo' in notes: breach=i
            if 'Vừa thoát vùng bán tháo' in notes and not fast and 1<=i-breach<=3:
                notes.append('Phục hồi nhanh – Khả năng vượt đỉnh ước tính 50%')
                fast=True
            if i<confirm: continue
            row=w[i-confirm]
            yellow=bool(t.yellow and t.Index in positive and f.macd.iloc[n+i]>0)
            if yellow: highs.append(t.high); hits+=1
            top=max(highs) if i>=25 and highs else None
            if top is not None and not broke_out and t.close>top:
                notes.append('Đã tăng giá sau khi gom')
                broke_out=True
            assert (row['date'],row['yellow'],row['notes'],row['top'])==(t.Index,yellow,notes,top)
            assert (pd.isna(case.support) and row['support'] is None) or abs(case.support-row['support'])<1e-8
            total+=1
            fast_notes+=sum('50%' in note for note in notes)
        historical+=1
        matched+=case.N in actual
    if symbol=='HCM':
        d=captured[0].set_index("date")
        print("HCM CURRENT / ARCHIVED long-divergence input, down-cross, MACD at wave termination")
        day=pd.Timestamp('2026-07-15')
        archive_inputs=pd.read_csv(raw/'HCM.csv',parse_dates=['date']).set_index('date')
        for source,df in [('current',d),('archive',archive_inputs)]:
            print(source,day.date(),df.loc[day,['rsi_bear_long','ema7_cross_down_sma30','macd']].to_dict())
        print("Archive rows on 16 July:",archive.loc[archive.date.eq('2026-07-16'),['peak1_date','warning']].to_string(index=False))
print('PASS archived warnings + actual accumulation:',historical,'windows;',total,'published window-days;',fast_notes,'fast notes;',matched,'anchors shared with current peak engine')
