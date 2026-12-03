"""TOPBOT QA toolkit: CODE-01..04 + E01-E15.
Chỉ topbot_score / topbot_signals thuộc Engine TOPBOT-V01 (giữ nguyên công thức).
swing_points chỉ là đáp án nhìn lại, KHÔNG dùng làm tín hiệu."""
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment


# ---------- Engine TOPBOT-V01 ----------
def topbot_score(df, n=20, atr_len=14, w_pos=0.4, w_ext=0.3, w_wick=0.2, w_vol=0.1):
    d = df.rename(columns=str.lower)
    d = d[d["volume"] > 0]
    h, l, c, o, v = d["high"], d["low"], d["close"], d["open"], d["volume"]
    pc = c.shift()
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / atr_len, adjust=False, min_periods=atr_len).mean().replace(0, np.nan)
    hh, ll = h.rolling(n).max(), l.rolling(n).min()
    pos = 2 * (c - ll) / (hh - ll).replace(0, np.nan) - 1
    ext = ((c - c.ewm(span=n, adjust=False).mean()) / atr / 3).clip(-1, 1)
    rng = (h - l).replace(0, np.nan)
    wick = (((h - np.maximum(c, o)) - (np.minimum(c, o) - l)) / rng).rolling(3, min_periods=1).mean()
    vr = (v / v.rolling(n).mean().replace(0, np.nan)).clip(0, 3) / 3
    score = 100 * (w_pos * pos + w_ext * ext + w_wick * wick + w_vol * vr * np.sign(ext))
    return score.clip(-100, 100).rename("topbot")


def topbot_signals(score, T=60):
    top = (score.shift() >= T) & (score < T)
    bot = (score.shift() <= -T) & (score > -T)
    return top, bot


# ---------- tiện ích ----------
def atr_wilder(df, n=14):
    pc = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def thin(sig, gap=5, mode="cluster"):
    """cluster: giữ tín hiệu đầu mỗi cụm (B). cooldown: bỏ tín hiệu trong gap phiên sau tín hiệu đã giữ (C)."""
    out = np.zeros(len(sig), bool)
    last = -10 ** 9
    for j in np.flatnonzero(sig.values):
        if j - last >= gap:
            out[j] = True
            last = j
        elif mode == "cluster":
            last = j
    return pd.Series(out, index=sig.index)


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def year_mask(df, lo, hi, w):
    """Mẫu thuộc [lo, hi] và cửa sổ w phiên sau vẫn nằm trong [lo, hi] (không vắt qua ranh giới giai đoạn)."""
    y = pd.Series(df.index.year, index=df.index)
    return (y >= lo) & (y <= hi) & y.shift(-w).between(lo, hi)


# ---------- SWING đối chứng (nhìn lại) ----------
def swing_points(df, n=3, k=2.0, atr_len=14):
    d = df.rename(columns=str.lower)
    h, l, c = d["high"], d["low"], d["close"]
    pc = c.shift()
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / atr_len, adjust=False, min_periods=atr_len).mean()
    w = 2 * n + 1
    is_high = h == h.rolling(w, center=True).max()
    is_low = l == l.rolling(w, center=True).min()
    both = is_high & is_low                      # E01
    is_high, is_low = is_high & ~both, is_low & ~both
    pts = []
    for i, date in enumerate(d.index):
        cands = []
        if is_high.iloc[i]:
            cands.append(("H", h.iloc[i]))
        if is_low.iloc[i]:
            cands.append(("L", l.iloc[i]))
        for t, p in cands:
            if not pts:
                pts.append([date, t, p])
                continue
            lt, lp = pts[-1][1], pts[-1][2]
            if t == lt:
                if (t == "H" and p > lp) or (t == "L" and p < lp):
                    pts[-1] = [date, t, p]
            elif abs(p - lp) >= k * atr.iloc[i]:
                pts.append([date, t, p])
    return [tuple(x) for x in pts]


# ---------- CODE-01: đúng / sai / hết hạn ----------
def outcome(df, atr, idx, side, k=1.5, H=10):
    i = df.index.get_loc(idx)
    a = atr.iloc[i]
    if not a > 0 or i + H >= len(df):            # E12
        return None
    c0 = df.close.iloc[i]
    up, dn = c0 + k * a, c0 - k * a
    for j in range(i + 1, i + H + 1):
        hu, hd = df.high.iloc[j] >= up, df.low.iloc[j] <= dn
        if hu and hd:
            return "sai"
        if hd:
            return "đúng" if side == "top" else "sai"
        if hu:
            return "đúng" if side == "bot" else "sai"
    return "hết hạn"


def evaluate(df, top, bot, k=1.5, H=10, eligible=None):
    atr = atr_wilder(df)
    el = pd.Series(True, index=df.index) if eligible is None else eligible.reindex(df.index, fill_value=False)
    rows, base = [], {}
    for side, sig in (("top", top), ("bot", bot)):
        rows += [(side, outcome(df, atr, i, side, k, H)) for i in sig[sig & el].index]
        r = [outcome(df, atr, i, side, k, H) for i in df.index[el]]
        r = [x for x in r if x]
        base[side] = np.mean([x == "đúng" for x in r]) if r else np.nan
    ev = pd.DataFrame(rows, columns=["side", "kq"]).dropna()
    cols = ["đúng", "sai", "hết hạn"]
    if ev.empty:
        out = pd.DataFrame(index=pd.Index(["top", "bot"], name="side"), columns=cols + ["n", "baseline", "lift"], dtype=float)
        out["n"] = 0
        out["baseline"] = pd.Series(base)
        out["dung_ci_lo"] = np.nan
        out["dung_ci_hi"] = np.nan
        return out
    out = ev.groupby("side")["kq"].value_counts(normalize=True).unstack(fill_value=0).reindex(columns=cols, fill_value=0)
    out["n"] = ev.groupby("side").size()
    out["baseline"] = pd.Series(base)
    out["lift"] = out["đúng"] - out["baseline"]
    ci = [wilson(int(round(p * n)), int(n)) for p, n in zip(out["đúng"], out["n"])]   # CI của tỷ lệ đúng, chưa phải CI của lift
    out["dung_ci_lo"] = [c[0] for c in ci]
    out["dung_ci_hi"] = [c[1] for c in ci]
    return out


# ---------- CODE-02/03: ghép pivot ----------
def assign(pi, sj, m, optimal=True):             # E09
    if not pi or not sj:
        return {}
    cost = np.abs(np.subtract.outer(pi, sj)).astype(float)
    cost[cost > m] = 1e6
    if optimal:
        r, c = linear_sum_assignment(cost)
        return {a: sj[b] for a, b in zip(r, c) if cost[a, b] <= m}
    used, out = set(), {}
    for a in range(len(pi)):
        free = [b for b in range(len(sj)) if b not in used and cost[a, b] <= m]
        if free:
            b = min(free, key=lambda x: cost[a, x])
            used.add(b)
            out[a] = sj[b]
    return out


def match_pivots(df, top, bot, pivots, m=5, eligible=None, optimal=True):
    atr = atr_wilder(df)
    last_ok = len(df) - 1 - m                    # E04
    ok = (lambda i: True) if eligible is None else (lambda i: bool(eligible.iloc[i]))
    rows = []
    for typ, sig in (("H", top), ("L", bot)):
        pv = [(df.index.get_loc(d), p) for d, t, p in pivots[:-1] if t == typ]   # E03
        pv = [(i, p) for i, p in pv if i <= last_ok and ok(i)]
        sj = [int(j) for j in np.flatnonzero(sig.values) if ok(j)]
        got = assign([i for i, _ in pv], sj, m, optimal)
        for a, (i, p) in enumerate(pv):
            if a not in got:
                rows.append((typ, "bỏ sót", np.nan, np.nan))
                continue
            j = got[a]
            aj = atr.iloc[j]
            if not aj > 0:
                continue
            lech = j - i                                                           # E10
            nhom = "báo sớm" if lech < 0 else "đúng ngày" if lech == 0 else "báo trễ"
            moved = (p - df.close.iloc[j]) / aj if typ == "H" else (df.close.iloc[j] - p) / aj   # E11
            rows.append((typ, nhom, lech, moved))
    r = pd.DataFrame(rows, columns=["loai", "nhom", "lech", "dao_chieu_atr"])
    if r.empty:
        return pd.DataFrame(columns=["n", "lech_median", "dao_chieu_atr", "ty_le"])
    tab = r.groupby(["loai", "nhom"]).agg(n=("nhom", "size"), lech_median=("lech", "median"),
                                          dao_chieu_atr=("dao_chieu_atr", "median"))
    tab["ty_le"] = tab["n"] / tab.groupby(level=0)["n"].transform("sum")
    return tab


# ---------- CODE-04: chống nhìn trước tương lai ----------
def lookahead_test(df, step=50, min_len=250):    # E05, E13, E14
    s = topbot_score(df)
    T, B = topbot_signals(s)
    n = 0
    for t in range(min_len, len(df), step):
        sc = topbot_score(df.iloc[:t])
        tc, bc = topbot_signals(sc)
        ix = sc.index
        same = (np.allclose(sc, s.loc[ix], equal_nan=True)
                and (tc.loc[ix] == T.loc[ix]).all() and (bc.loc[ix] == B.loc[ix]).all())
        assert same, f"lookahead: lệch tại {df.index[t - 1]}"
        n += 1
    assert n > 0, "dữ liệu quá ngắn, chưa chạy lượt nào"
    return n
