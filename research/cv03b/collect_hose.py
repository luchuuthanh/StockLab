"""Manual CV03B collection; no deployment or git writes."""
import sys, subprocess, re, json, time, fcntl
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from cophieu68_import import fetch_cophieu68_listing, fetch_cophieu68_history
START=pd.Timestamp("2021-12-02")
END=pd.Timestamp("2026-12-02")
OUT=ROOT/"research/cv03b/data"
COLS=["symbol","date","open","high","low","close","volume"]
def save(df,path):
    tmp=path.with_suffix(".tmp")
    df.to_csv(tmp,index=False)
    tmp.replace(path)
def main():
    branch=subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()
    if branch!="research/cv03b": raise RuntimeError("Wrong branch")
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/"collector.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run()
def run():
    universe=OUT/"HOSE_UNIVERSE.csv"
    if not universe.exists():
        u=fetch_cophieu68_listing()
        u=u[(u.exchange=="HOSE") & u.symbol.str.fullmatch(r"[A-Z]{3}")].drop_duplicates("symbol")
        if u.empty: raise RuntimeError("Empty universe")
        save(u,universe)
    u=pd.read_csv(universe)
    raw=OUT/"raw"; raw.mkdir(exist_ok=True)
    qa=OUT/"DATA_QA.csv"
    records={}
    if qa.exists(): records={r["symbol"]:r for r in pd.read_csv(qa).to_dict("records")}
    for symbol in u.symbol:
        if not re.fullmatch(r"[A-Z]{3}",symbol): raise ValueError("Invalid ticker")
        path=raw/(symbol+".csv")
        if path.exists() and records.get(symbol,{}).get("status")=="collected": continue
        try:
            d=fetch_cophieu68_history(symbol,max_pages=120,start_date=START-pd.Timedelta(days=40))
            d=d[COLS].sort_values("date")
            if d.empty or d.date.duplicated().any() or d.isna().any().any(): raise ValueError("Empty, duplicate or missing")
            if ((d.high<d[["open","low","close"]].max(axis=1)) | (d.low>d[["open","high","close"]].min(axis=1)) | (d.low<=0) | (d.volume<0)).any(): raise ValueError("Invalid OHLCV")
            d["vol10"]=d.volume.rolling(10,min_periods=10).mean()
            d=d[d.date.between(START,END)]
            if d.empty: raise ValueError("No rows in period")
            save(d,path)
            records[symbol]={"symbol":symbol,"status":"collected","rows":len(d),"first":str(d.date.min().date()),"last":str(d.date.max().date()),"vol10":float(d.vol10.iloc[-1]),"coverage":"unverified","error":""}
        except Exception as exc:
            records[symbol]={"symbol":symbol,"status":"error","error":str(exc)}
        save(pd.DataFrame(records.values()),qa)
        print(symbol,records[symbol],flush=True)
        time.sleep(1)
    good=[raw/(s+".csv") for s in u.symbol if records.get(s,{}).get("status")=="collected"]
    if good:
        allbars=pd.concat([pd.read_csv(p) for p in good],ignore_index=True)
        save(allbars,OUT/"HOSE_D1_5Y.csv")
        latest=allbars.groupby("symbol").tail(1)
        save(latest[(latest.date==str(END.date())) & (latest.vol10>50000)],OUT/"HOSE_VOL10_PASS.csv")
    if len(good)!=len(u): raise RuntimeError("Partial collection; rerun to retry failures")
if __name__=="__main__": main()
