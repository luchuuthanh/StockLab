"""CV03-02 event scoring; reference labels must be independently supplied.
Session offsets are from the same sorted trading calendar. No return labels.
Fixed pilot window: 0..3 sessions after reference confirmation.
Score only complete observation windows; split chronologically before matching.
"""
def onset_sessions(sessions):
    """Collapse consecutive daily state observations to onset sessions."""
    s = sorted(set(sessions))
    return [x for i,x in enumerate(s) if i == 0 or x != s[i-1]+1]

def score(alerts, reference, window=3):
    if window < 0:
        raise ValueError("negative window")
    a, e = sorted(set(alerts)), sorted(set(reference))
    used, delays, fp = set(), [], 0
    for x in a:
        j = next((i for i,y in enumerate(e) if i not in used and 0 <= x-y <= window), None)
        if j is None:
            fp += 1
        else:
            used.add(j)
            delays.append(x-e[j])
    tp, fn = len(used), len(e)-len(used)
    return dict(tp=tp, fp=fp, fn=fn, delays=delays,
                precision=tp/len(a) if a else None,
                false_alert_rate=fp/len(a) if a else None,
                recall=tp/len(e) if e else None,
                miss_rate=fn/len(e) if e else None)

if __name__ == "__main__":
    assert onset_sessions([1,2,2,3,5]) == [1,5]
    r=score([10,22,40],[10,20,30])
    assert (r["tp"],r["fp"],r["fn"],r["delays"]) == (2,1,1,[0,2])
    r=score([9,10,10,14],[10])
    assert (r["tp"],r["fp"],r["fn"],r["delays"]) == (1,2,0,[0])
    assert score([], [1])["fn"] == 1
    print("4 synthetic assertions passed")

def score_split(alerts, reference, start, stop, window=3, *, alert_kind="state"):
    """Inclusive start, exclusive stop; censor incomplete boundary windows.
    For one symbol and alert type, use 'state' for daily observations or
    'event' for distinct event dates. Collapse states before splitting.
    Exclude alerts potentially matching
    references outside the eligible interval. Report excluded counts.
    """
    if window < 0 or stop-start <= 2*window:
        raise ValueError("invalid observation interval")
    if alert_kind == "state":
        a = onset_sessions(alerts)
    elif alert_kind == "event":
        a = sorted(set(alerts))
    else:
        raise ValueError("alert_kind must be 'state' or 'event'")
    e=sorted(set(reference))
    eligible=[y for y in e if start <= y < stop-window]
    excluded=[y for y in e if y not in eligible]
    inside=[x for x in a if start <= x < stop]
    # Boundary ambiguity: do not count alerts attributable to censored events.
    clean=[x for x in inside if not any(0 <= x-y <= window for y in excluded)]
    # Also censor reference events whose matching windows overlap excluded events.
    ambiguous=[y for y in eligible if any(abs(y-z)<=window for z in excluded)]
    eligible=[y for y in eligible if y not in ambiguous]
    clean=[x for x in clean if not any(0 <= x-y <= window for y in ambiguous)]
    r=score(clean,eligible,window)
    r.update(alert_count=len(clean),reference_count=len(eligible),
             excluded_alerts=len(inside)-len(clean),
             excluded_references=sum(start<=y<stop for y in e)-len(eligible))
    return r

def test_split():
    r=score_split([9,10,11,15,22,29],[9,15,20,25,28],10,30)
    assert (r["tp"],r["fp"],r["fn"],r["delays"]) == (2,0,0,[0,2])
    assert r["excluded_references"] == 2
    assert r["excluded_alerts"] == 1
    r=score_split([12,18],[12,15,20],10,30)
    assert (r["tp"],r["fp"],r["fn"]) == (2,0,1)
    assert score_split([],[],10,30)["precision"] is None
    for kind, expected in (("state", (1, 0, 1)), ("event", (2, 0, 0))):
        result = score_split([12, 13, 13], [12, 13], 0, 30, alert_kind=kind)
        assert (result["tp"], result["fp"], result["fn"]) == expected

if __name__ == "__main__":
    test_split()
    print("split boundary assertions passed")
