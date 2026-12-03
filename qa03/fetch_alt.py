import traceback
from pathlib import Path
import pandas as pd
from vnstock import Vnstock
out=Path("qa03/data_alt")
out.mkdir(parents=True,exist_ok=True)
failed=[]
for sym in ("FPT","GAS","HPG"):
    try:
        d=Vnstock().stock(symbol=sym,source="VCI").quote.history(start="2021-12-02",end="2026-12-02",interval="1D")
        d=d.rename(columns={"time":"date"})
        d=d[["date","open","high","low","close","volume"]]
        d.to_csv(out/f"{sym}.csv",index=False)
        print(sym,len(d),d.date.min(),d.date.max(),flush=True)
    except Exception:
        traceback.print_exc()
        failed.append(sym)
if failed: raise SystemExit("Failed: "+",".join(failed))
