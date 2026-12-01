"""Run locally: python research/rrt/test_cv03_exact_engine.py ARTIFACT.zip OUTPUT.csv"""
import sys, pathlib, zipfile, re, json, collections
import pandas as pd
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))
from cv03_trial_engine import chart_events, features
def run(archive, output):
    rows=[]
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not re.fullmatch(r'[A-Z0-9]{3}\.csv',name): continue
            d=pd.read_csv(z.open(name))[['date','open','high','low','close','volume']]
            symbol=name[:3]
            events=chart_events(d,symbol)
            json.dumps(events,allow_nan=False)
            assert len(events)==len({e['id'] for e in events}),symbol
            by=collections.defaultdict(list)
            for e in events: by[e['time']].append(e['kind'])
            active=False
            for day,r in features(d.set_index('date')).iterrows():
                kinds=by[day]
                if 'reentry_end' in kinds: active=False
                if 'reentry_note' in kinds: active=True
                assert not (active and r.ema7<r.sma30),(symbol,day,'band')
                if 'confirmed_wave_end' in kinds:
                    assert r.ema7<r.sma30 and r.macd<0,(symbol,day,'end')
            rows.append(dict(symbol=symbol,rows=len(d),events=len(events),**collections.Counter(e['kind'] for e in events)))
    assert len(rows)==32 and sum(r['rows'] for r in rows)==41600
    pd.DataFrame(rows).fillna(0).to_csv(output,index=False)
if __name__=='__main__': run(*sys.argv[1:])
