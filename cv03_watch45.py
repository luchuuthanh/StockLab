"""Causal HT15 overlay; caller supplies N and existing accumulation eligibility."""
import pandas as pd

def watch45(bars, n, eligible):
    if not bars.index.is_unique or not bars.index.is_monotonic_increasing:
        raise ValueError('invalid session order')
    if not eligible.index.equals(bars.index) or len(eligible)!=len(bars) or not 15<=n<len(bars):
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
        yellow=bool(i<25 and pd.notna(support) and active and pd.notna(eligible.iloc[n+i]) and eligible.iloc[n+i] and pd.notna(r.high) and pd.notna(r.low) and pd.notna(r.close))
        if yellow: highs.append(r.high)
        if i==25: top=max(highs) if highs else None
        if i>=25 and top is not None and not breakout and r.close>top:
            breakout=True; notes.append('Đã tăng giá sau khi gom')
        rows.append(dict(date=r.Index,offset=i,support=support,yellow=yellow,top=top,notes=notes))
    return rows


def confirmed_windows(features, peak_rows, events):
    """One independent window per confirmed cross. Never publish a bar before confirmation."""
    if peak_rows.empty:
        return []
    bars = features.set_index("date")
    warnings = peak_rows.loc[peak_rows.warning, "date"]
    starts = bars.ema7_cross_down_sma30 & bars.index.isin(warnings)
    # These are positive accumulation states actually emitted by alerts().
    accumulation = {"bat_dau_gom", "tai_gom", "gom_tich_luy", "canh_bao_song_lon"}
    days = {event["time"] for event in events if event["kind"] in accumulation}
    eligible = pd.Series(bars.index.strftime("%Y-%m-%d").isin(days), index=bars.index) & bars.macd.gt(0)
    crosses_up = bars.ema7.gt(bars.sma30) & bars.ema7.shift().le(bars.sma30.shift())
    output = []
    for n, start in enumerate(starts):
        if not start or n < 15:
            continue
        confirm = next((j for j in range(n+1, min(n+3, len(bars))) if crosses_up.iloc[j]), None)
        if confirm is None:
            continue
        visible = eligible.copy()
        visible.iloc[n:confirm] = False
        # Track support from N, but pre-confirmation bars never contribute yellow highs.
        for row in watch45(bars, n, visible):
            if row["offset"] < confirm-n:
                continue
            row.update(date=row["date"].strftime("%Y-%m-%d"), N=bars.index[n].strftime("%Y-%m-%d"),
                       confirmed=bars.index[confirm].strftime("%Y-%m-%d"))
            for key in ("support", "top"):
                if pd.isna(row[key]):
                    row[key] = None
            output.append(row)
    return output
