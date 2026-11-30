"""Generate review candidates, never overwrite raw or promote to production."""
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd
from research.sl_dq01 import audit

def candidate(row, probe):
    if probe.get("status")!="candidate_unverified":
        return {"status":"third_source_required"}
    if str(row["symbol"])!=probe["symbol"] or pd.Timestamp(row["date"]).strftime("%Y-%m-%d")!=probe["date"]:
        raise ValueError("identity mismatch")
    f=probe["raw_fields"]
    keys=dict(open="Mở cửa",high="Cao nhất",low="Thấp nhất",close="Đóng cửa")
    raw={k:Decimal(f[v]) for k,v in keys.items()}
    adj=Decimal(f["Đóng cửa ĐC"])
    if min(raw.values())<=0 or adj<=0 or not raw["low"]<=min(raw["open"],raw["close"])<=max(raw["open"],raw["close"])<=raw["high"]:
        raise ValueError("invalid secondary OHLC")
    factor=adj/raw["close"]
    prices={k:float((v*factor/100).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)) for k,v in raw.items()}
    volume=int(f["Khối lượng"].replace(".",""))
    result=dict(symbol=probe["symbol"],date=probe["date"],**prices,volume=volume)
    valid=audit(pd.DataFrame([result]))["passed"]
    return dict(status="review_required",source=probe["source"],factor=str(factor),candidate=result,ohlcv_valid=bool(valid),volume_matches=bool(volume==row["volume"]),close_matches=bool(abs(prices["close"]-float(row["close"]))<0.005),original={k:str(row[k]) for k in [*keys,"volume"]},promotion_allowed=False)
