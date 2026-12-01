"""Causal HT15 overlay; caller supplies N and existing accumulation eligibility."""
import pandas as pd

def watch45(bars, n, eligible):
    if not bars.index.is_unique or not bars.index.is_monotonic_increasing:
        raise ValueError('invalid session order')
    if len(eligible)!=len(bars) or not 15<=n<len(bars):
        raise ValueError('invalid eligibility or N')
    prior=bars.iloc[n-15:n]
    support=prior.loc[prior.close>=prior.low*1.015,'low'].min()
    active=True; highs=[]; top=None; breach=None; fast=False; breakout=False; rows=[]
    for i,r in enumerate(bars.iloc[n:n+45].itertuples()):
        notes=[]
        if pd.notna(support):
            if active and r.low<support*.985:
                active=False; breach=i; notes.append('Vào vùng bán tháo')
            elif not active and r.close>support*1.015:
                active=True; notes.append('Vừa thoát vùng bán tháo')
                if not fast and 1<=i-breach<=3:
                    fast=True; notes.append('Phục hồi nhanh – Khả năng vượt đỉnh ước tính 50%')
        yellow=bool(i<25 and pd.notna(support) and active and eligible.iloc[n+i])
        if yellow: highs.append(r.high)
        if i==25: top=max(highs) if highs else None
        if i>=25 and top is not None and not breakout and r.close>top:
            breakout=True; notes.append('Đã tăng giá sau khi gom')
        rows.append(dict(date=r.Index,offset=i,support=support,yellow=yellow,top=top,notes=notes))
    return rows
