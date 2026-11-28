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
