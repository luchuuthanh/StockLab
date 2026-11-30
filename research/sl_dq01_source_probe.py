"""Read-only source probe. Never automatically replace primary bars."""
import pandas as pd
import requests
from io import StringIO
from datetime import datetime
import re

def probe(symbol, day):
    assert re.fullmatch(r"[A-Z0-9]{3,6}",symbol)
    date=datetime.strptime(day,"%Y-%m-%d").strftime("%d/%m/%Y")
    url=f"https://web.stockbiz.vn/Stocks/{symbol}/LookupQuote.aspx"
    r=requests.get(url,params={"Date":date},timeout=25)
    r.raise_for_status()
    for table in pd.read_html(StringIO(r.text)):
        cols=[str(c).strip() for c in table.columns]
        required=["Ngày","Mở cửa","Cao nhất","Thấp nhất","Đóng cửa","Đóng cửa ĐC","Khối lượng"]
        if not all(c in cols for c in required): continue
        hit=table.loc[table["Ngày"].astype(str).str.strip()==date]
        if len(hit)!=1: continue
        row=hit.iloc[0]
        return {"symbol":symbol,"date":day,"source":r.url,"raw_fields":{c:str(row[c]) for c in required},"status":"candidate_unverified"}
    return {"symbol":symbol,"date":day,"source":r.url,"status":"no_exact_row"}

if __name__=="__main__":
    import json
    for symbol,day in [("REE","2025-05-06"),("REE","2025-05-07"),("DPM","2025-05-06")]:
        try: print(json.dumps(probe(symbol,day),ensure_ascii=False))
        except Exception as e: print(json.dumps({"symbol":symbol,"date":day,"status":"failed","error_type":type(e).__name__}))
