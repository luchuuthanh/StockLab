"""Experimental daily trend overlay derived from visible chart features."""
import pandas as pd


def daily_zones(history):
    bars = history.sort_values("date", kind="stable").drop_duplicates("date", keep="last").copy()
    close = bars["close"]
    for length in (8, 21, 100, 200):
        bars[f"EMA{length}"] = close.ewm(span=length, adjust=False, min_periods=length).mean()

    fast, slow = bars["EMA8"], bars["EMA21"]
    bars["Vùng"] = pd.Series(pd.NA, index=bars.index, dtype="string")
    bars.loc[fast.ge(slow), "Vùng"] = "Xanh"
    bars.loc[fast.lt(slow), "Vùng"] = "Hồng"
    support = bars["low"].shift().rolling(20).min()
    resistance = bars["high"].shift().rolling(20).max()
    bars["Hỗ trợ"], bars["Kháng cự"] = support, resistance
    bars["Hồi từ hỗ trợ"] = bars["low"].le(support) & close.gt(support) & close.gt(bars["open"])
    # The preceding candle must set or match the lowest low in its 20-bar window.
    previous_low = bars["low"].shift()
    at_twenty_bar_low = previous_low.eq(support)
    bars["Hồi sau đáy 20 phiên"] = at_twenty_bar_low & close.gt(bars["high"].shift()) & close.gt(bars["open"])
    bars["Hồi T+"] = fast.gt(slow) & close.gt(fast) & close.shift().le(fast.shift())
    bars["Cảnh báo chỉnh"] = fast.lt(slow) & fast.shift().ge(slow.shift())
    return bars


def render_zones(history, start, symbol):
    import plotly.graph_objects as go
    import streamlit as st

    bars = daily_zones(history)
    visible = bars.loc[bars["date"].ge(pd.Timestamp(start))]
    fig = go.Figure()
    for zone, fill in (("Xanh", "rgba(0,170,115,.32)"), ("Hồng", "rgba(220,72,165,.30)")):
        mask = visible["Vùng"].eq(zone).fillna(False)
        for column, area in (("EMA8", None), ("EMA21", "tonexty")):
            fig.add_scatter(x=visible["date"], y=visible[column].where(mask), mode="lines",
                            line=dict(width=0), fill=area, fillcolor=fill, connectgaps=False,
                            hoverinfo="skip", showlegend=False)
    fig.add_candlestick(x=visible["date"], open=visible["open"], high=visible["high"],
                        low=visible["low"], close=visible["close"], name=symbol)
    for column, color in (("Hỗ trợ", "#28885e"), ("Kháng cự", "#cf5254"),
                          ("EMA100", "#9b46c9"), ("EMA200", "#28a7c6")):
        fig.add_scatter(x=visible["date"], y=visible[column], name=column,
                        mode="lines", line=dict(color=color, width=1.3))
    for signal, anchor, marker in (("Hồi từ hỗ trợ", "low", "diamond"),
                                   ("Hồi sau đáy 20 phiên", "low", "star"),
                                   ("Hồi T+", "low", "triangle-up"),
                                   ("Cảnh báo chỉnh", "high", "triangle-down")):
        hits = visible.loc[visible[signal]]
        fig.add_scatter(x=hits["date"], y=hits[anchor], mode="markers", name=signal,
                        marker=dict(symbol=marker, size=10))
    fig.update_layout(height=450, xaxis_rangeslider_visible=False, margin=dict(l=0,r=0,t=8,b=0),
                      legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Công thức thử nghiệm StockLab trên D1. Dải EMA8/21 xanh khi EMA8 ≥ EMA21. "
               "Hỗ trợ và kháng cự lấy đáy thấp nhất và đỉnh cao nhất của 20 phiên trước. "
               "Hồi từ hỗ trợ khi nến xanh chạm hoặc xuyên hỗ trợ rồi đóng trên mức đó. "
               "Dấu sao đánh dấu phiên xanh đóng trên đỉnh phiên trước, sau khi phiên trước tạo đáy 20 phiên. "
               "Hồi T+ khi giá cắt lên EMA8 trong vùng xanh. Cảnh báo chỉnh khi EMA8 cắt xuống EMA21. "
               "Tín hiệu phiên đang giao dịch có thể thay đổi đến lúc đóng cửa.")
