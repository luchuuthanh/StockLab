"""Research chart adapter: one flag per contiguous reentry interval."""
def intervals(rows):
    result=[]
    active=None
    for row in rows:
        date=row["date"]
        if row["reentry_note"]:
            if active is None:
                active=dict(start=date,end=date,sessions=0,open=True)
            active["end"]=date
            active["sessions"]+=1
        elif active is not None:
            active["open"]=False
            result.append(active)
            active=None
    if active is not None:
        result.append(active)
    return result

def add_reentry_bands(fig, rows):
    for band in intervals(rows):
        fig.add_vrect(x0=band["start"],x1=band["end"],fillcolor="#EAB308",opacity=0.13,line_width=0,layer="below")
        fig.add_annotation(x=band["start"],y=1,yref="paper",text="⚑ Canh mua lại SMA30",showarrow=False,xanchor="left",hovertext=f'{band["start"]} – {band["end"]}: {band["sessions"]} phiên')
    return fig

if __name__=="__main__":
    rows=[dict(date=i,reentry_note=v) for i,v in enumerate([False,True,True,False,True])]
    assert intervals(rows)==[dict(start=1,end=2,sessions=2,open=False),dict(start=4,end=4,sessions=1,open=True)]
    assert intervals([])==[]
    print("Reentry interval tests passed")
