"""Experimental causal peak2 watch; independent of legacy signals."""
import pandas as pd

def evaluate(d, pivot=5):
    rows=[]; p1=None; trough=None; watch=False; n=None; note=False; crossed=False; confirmed=False; provisional=False
    for t in range(len(d)):
        r=d.iloc[t]
        p=t-pivot
        if p>=pivot:
            h=d.high.iloc[p]
            if h>d.high.iloc[p-pivot:p].max() and h>d.high.iloc[p+1:t+1].max():
                if not watch:
                    p1=p; trough=None
            if p1 is not None and p>p1 and d.low.iloc[p]<d.low.iloc[p-pivot:p].min() and d.low.iloc[p]<d.low.iloc[p+1:t+1].min():
                trough=p
        if p1 is None or trough is None: continue
        base=d.high.iloc[p1]; threshold=base*1.01
        onset = not watch and r.high>=base*.95 and t>trough
        if onset:
            watch=True; crossed=False; confirmed=False
        if not watch: continue
        if r.ema7_cross_down_sma30: crossed=True; note=False
        if n is None and r.high>threshold and not confirmed: n=t; note=False; provisional=False
        age=t-n if n is not None else None
        event=""
        if age==3:
            provisional=r.close>threshold
            if provisional: event="continuation_pending"
        if age==4:
            confirmed=bool(provisional and r.close>threshold)
            if confirmed: note=False; event="continuation"
            else: note=not crossed and r.ema7>=r.sma30; event="failed_breakout"
        rows.append(dict(date=r.date,onset=onset,peak1_date=d.date.iloc[p1],peak1=base,threshold=threshold,close=r.close,ema7=r.ema7,sma30=r.sma30,breakout_date=d.date.iloc[n] if n is not None else None,age=age,event=event,warning=not confirmed,reentry_note=note and not confirmed,near_sma30_pct=100*(r.close/r.sma30-1)))
        if age==4:
            if confirmed:
                watch=False; p1=None; trough=None; note=False
            n=None
        if crossed and r.macd<0 and r.rsi_bear_long:
            watch=False; p1=None; trough=None; n=None; note=False
    return pd.DataFrame(rows)
