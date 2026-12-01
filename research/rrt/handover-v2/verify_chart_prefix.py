"""Compare chart indicators, markers, and all published details to fresh Replay prefixes."""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from cv03_chart_view import chart_payload
bars=pd.read_csv(Path(sys.argv[1])/'HCM-raw.csv')
full=chart_payload(bars,'HCM',bars.date.iloc[-1])
for day in [bars.date.iloc[0],bars.date.iloc[29],'2026-07-14','2026-07-15','2026-07-16','2026-08-26']:
    partial=chart_payload(bars[bars.date<=day],'HCM',day)
    for key,field in [('bars','date'),('watch','date'),('events','time')]:
        assert partial[key]==[row for row in full[key] if row[field]<=day],(day,key)
    for i,markers in enumerate(partial['trades']):
        assert markers==[m for m in full['trades'][i] if m['time']<=day],(day,i)
    print('PASS prefix',day,'indicators, all 5 original trade sets, CV03 and HT15')
