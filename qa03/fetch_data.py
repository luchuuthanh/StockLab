from pathlib import Path
import sys, json, datetime, traceback
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cophieu68_import import fetch_cophieu68_history
OUT=Path("qa03/data")
OUT.mkdir(parents=True,exist_ok=True)
start=pd.Timestamp("2021-12-02")
end=pd.Timestamp("2026-12-02")
failed=[]
for sym in ("FPT","GAS","HPG"):
    try:
        d=fetch_cophieu68_history(sym,max_pages=120,start_date=start)
        d=d.loc[d.date.between(start,end),["date","open","high","low","close","volume"]].sort_values("date")
        d.to_csv(OUT/f"{sym}.csv",index=False)
        meta={"source":"https://cophieu68.vn/quote/history.php?id="+sym.lower(),"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"rows":len(d),"adjustment":"unverified","first":str(d.date.min()),"last":str(d.date.max())}
        (OUT/f"{sym}_source.json").write_text(json.dumps(meta,indent=2))
        print(sym,meta,flush=True)
        if len(d)<1000 or d.date.min()>start+pd.Timedelta(days=7) or d.date.max()!=end:
            raise ValueError("Incomplete history")
    except Exception:
        traceback.print_exc()
        failed.append(sym)
if failed:
    raise SystemExit("Failed: "+",".join(failed))
