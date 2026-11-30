"""SL-DQ01 research pilot. Never mutate source prices."""
import pandas as pd
import numpy as np

def audit(raw, expected_dates=None):
    d=raw.copy()
    dates=pd.to_datetime(d["date"],errors="coerce").dt.normalize()
    p=d[["open","high","low","close","volume"]].apply(pd.to_numeric,errors="coerce")
    flags=pd.DataFrame(index=d.index)
    flags["invalid_date"]=dates.isna()
    flags["duplicate_date"]=dates.duplicated(keep=False)
    flags["nonfinite"]=~np.isfinite(p).all(axis=1)
    flags["invalid_price"]=(p.iloc[:,:4]<=0).any(axis=1)
    flags["invalid_volume"]=p.volume<0
    flags["invalid_range"]=(p.high<p[["open","close","low"]].max(axis=1))|(p.low>p[["open","close","high"]].min(axis=1))
    bad=flags.any(axis=1)
    missing=[] if expected_dates is None else sorted(set(pd.to_datetime(expected_dates).normalize())-set(dates.dropna()))
    quarantine=d.loc[bad].copy()
    quarantine["reason"]=[",".join(flags.columns[row]) for row in flags.loc[bad].to_numpy(dtype=bool)]
    chart=d.copy()
    chart.loc[bad,["open","high","low","close","volume"]]=np.nan
    return dict(passed=not bad.any() and not missing,quarantine=quarantine,chart=chart,missing=missing,calendar_verified=expected_dates is not None)

if __name__=="__main__":
    d=pd.DataFrame(dict(date=["2025-05-06","2025-05-07"],open=[17.67,10],high=[17.82,12],low=[17.38,9],close=[17.36,11],volume=[2113500,100]))
    before=d.copy(deep=True)
    a=audit(d)
    assert not a["passed"] and len(a["quarantine"])==1
    assert pd.isna(a["chart"].iloc[0].close)
    assert a["chart"].iloc[1].close==11
    assert d.equals(before)
    assert audit(d.iloc[1:])["passed"]
    assert not audit(pd.concat([d.iloc[1:]]*2,ignore_index=True))["passed"]
    assert audit(d.iloc[:0])["quarantine"].empty
    assert audit(d.iloc[1:])["quarantine"].empty
    print("SL-DQ01 synthetic tests passed")
