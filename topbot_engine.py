import numpy as np
import pandas as pd

def topbot_score(df, n=20, atr_len=14, w_pos=0.4, w_ext=0.3, w_wick=0.2, w_vol=0.1):
    d = df.rename(columns=str.lower)
    d = d[d["volume"] > 0]
    h, l, c, o, v = d["high"], d["low"], d["close"], d["open"], d["volume"]
    prev_c = c.shift()
    tr = pd.concat([h-l, (h-prev_c).abs(), (l-prev_c).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/atr_len, adjust=False, min_periods=atr_len).mean().replace(0,np.nan)
    hh, ll = h.rolling(n).max(), l.rolling(n).min()
    pos = 2*(c-ll)/(hh-ll).replace(0,np.nan)-1
    ext = ((c-c.ewm(span=n,adjust=False).mean())/atr/3).clip(-1,1)
    rng = (h-l).replace(0,np.nan)
    upper = h-np.maximum(c,o)
    lower = np.minimum(c,o)-l
    wick = ((upper-lower)/rng).rolling(3,min_periods=1).mean()
    vr = (v/v.rolling(n).mean().replace(0,np.nan)).clip(0,3)/3
    score = 100*(w_pos*pos+w_ext*ext+w_wick*wick+w_vol*vr*np.sign(ext))
    return score.clip(-100,100).rename("topbot")

def topbot_signals(score,T=60):
    return (score.shift()>=T)&(score<T), (score.shift()<=-T)&(score>-T)
