"""Experimental price-only reference, not a validated wave label."""
def reference_events(high, low, close, radius=3):
    if not (len(high)==len(low)==len(close)) or radius<1:
        raise ValueError("invalid input")
    peaks=[]; troughs=[]; events=[]
    broken=None
    for t in range(len(close)):
        p=t-radius
        if p>=radius:
            neighbors=[j for j in range(p-radius,t+1) if j!=p]
            if all(high[p]>high[j] for j in neighbors):
                peaks.append((p,high[p]))
            if all(low[p]<low[j] for j in neighbors):
                troughs.append((p,low[p]))
        if len(peaks)>=2 and len(troughs)>=2:
            a,b=peaks[-2:]; c,d=troughs[-2:]
            # Rising structure must precede break of last confirmed trough.
            if b[1]>a[1] and d[1]>c[1] and a[0]<d[0]<b[0] and broken!=d[0]:
                if close[t]<d[1]:
                    events.append(t)
                    broken=d[0]
    return events

if __name__=="__main__":
    x=[1,3,2,5,4,6,3,2]
    assert reference_events(x,x,x,1)==[6]
    for n in range(len(x)+1):
        assert reference_events(x[:n],x[:n],x[:n],1)==[t for t in reference_events(x,x,x,1) if t<n]
    print("structure reference synthetic and prefix checks passed")
