"""Research-only one-to-one event matching, per symbol/state/split.
Signed delays: negative = early. Windows fixed before evaluation.
Exclude boundary-censored events and report unmatched alerts separately.
"""
def match(events, alerts, late=3, early=0):
    if min(late, early) < 0:
        raise ValueError('negative window')
    for seq in (events, alerts):
        if list(seq) != sorted(set(seq)):
            raise ValueError('expected sorted unique session indices')
    used = set()
    pairs = []
    for e in events:
        for i, a in enumerate(alerts):
            if i not in used and e-early <= a <= e+late:
                used.add(i)
                pairs.append((e,a))
                break
    tp = len(pairs)
    return dict(tp=tp, fp=len(alerts)-tp, fn=len(events)-tp,
                delays=[a-e for e,a in pairs],
                precision=tp/len(alerts) if alerts else None,
                recall=tp/len(events) if events else None)

if __name__ == '__main__':
    cases = [([1,10,20],[1,12,40],3,0,(2,1,1,[0,2])),
             ([1,2],[2],3,0,(1,0,1,[1])),
             ([5],[4],3,0,(0,1,1,[])),
             ([5],[4],3,1,(1,0,0,[-1])),
             ([5,6],[4],3,2,(1,0,1,[-1])),
             ([],[],3,0,(0,0,0,[]))]
    for e,a,l,b,expected in cases:
        r=match(e,a,l,b)
        assert tuple(r[k] for k in ('tp','fp','fn','delays')) == expected
    try:
        match([1,1],[])
    except ValueError:
        pass
    else:
        raise AssertionError('duplicate accepted')
    print('7/7 synthetic tests passed')
