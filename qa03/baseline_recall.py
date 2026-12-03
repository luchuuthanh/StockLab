"""TB-QA03 bổ sung: mốc ngẫu nhiên cho tỷ lệ bắt pivot (recall).

- Chỉ dùng dữ liệu <= 2025 (giống giai đoạn chọn lọc). Không đọc holdout.
- Không sửa công thức, tín hiệu hay tham số. Tái dùng đúng hàm của topbot_qa/run_qa03.
- Mốc ngẫu nhiên: dịch vòng chuỗi tín hiệu đi một độ lệch ngẫu nhiên (>= 20 phiên),
  giữ nguyên số tín hiệu và mức dồn cụm, rồi ghép lại với cùng bộ pivot.
- p = (1 + số lần mốc ngẫu nhiên >= thực tế) / (N + 1).
  Mốc ngẫu nhiên chỉ trả lời "có hơn rải bừa không", chưa chứng minh có giá trị giao dịch.
- CẢNH BÁO: chỉ báo dựa trên vị trí giá trong biên độ gần đây thì tín hiệu luôn nằm gần đỉnh/đáy cục bộ,
  kể cả trên dữ liệu ngẫu nhiên (bước đi ngẫu nhiên). Vì vậy "vượt mốc ngẫu nhiên" là điều kiện cần,
  không phải bằng chứng. Phải so thêm với RSI14 (cùng phép đo) và với mức vượt trên dữ liệu mô phỏng.
"""
import argparse, glob, hashlib, json, os, sys
import numpy as np
import pandas as pd
from topbot_qa import *
from run_qa03 import load, SYMS, M


def prepare(path):
    df = load(path)
    df = df[~df.index.duplicated()]
    df = df[df.volume > 0]
    s = topbot_score(df)
    df = df.loc[s.index]
    top, bot = topbot_signals(s)
    sets = {"A": (top, bot),
            "B": (thin(top), thin(bot)),
            "C": (thin(top, mode="cooldown"), thin(bot, mode="cooldown"))}
    r = rsi(df.close)
    sets["RSI14"] = ((r.shift() >= 70) & (r < 70), (r.shift() <= 30) & (r > 30))
    liq = df.volume.rolling(10).mean() > 50_000
    sel = df.index[df.index.year <= 2025]
    d = df.loc[sel]
    sets = {k: (t.loc[sel], b.loc[sel]) for k, (t, b) in sets.items()}
    el = liq.loc[sel] & year_mask(d, 2022, 2025, M)
    piv = swing_points(d, n=3, k=2.0)
    return d, sets, piv, el


def pivot_idx(d, piv, el, m=M):
    last_ok = len(d) - 1 - m
    ok = el.values
    out = {"H": [], "L": []}
    for dt, t, p in piv[:-1]:
        i = d.index.get_loc(dt)
        if i <= last_ok and ok[i]:
            out[t].append(i)
    return out


def hits(pi, sig_arr, el_arr, m=M):
    sj = [int(j) for j in np.flatnonzero(sig_arr & el_arr)]
    return len(assign(pi, sj, m, optimal=True))


def main(raw_dir="qa03/data_raw", manifest="qa03/manifest.json", out="qa03/out",
         n_iter=1000, seed=20261203, skip_sha=False):
    os.makedirs(out, exist_ok=True)
    man = json.load(open(manifest))
    paths = {os.path.basename(p)[:-4]: p for p in glob.glob(f"{raw_dir}/**/*.csv", recursive=True)}
    for sym in SYMS:
        if sym not in paths:
            sys.exit(f"thiếu {sym}.csv")
        if not skip_sha:
            got = hashlib.sha256(open(paths[sym], "rb").read()).hexdigest()
            if got != man["sha256"][sym]:
                sys.exit(f"{sym}: SHA-256 không khớp ({got})")
    print("SHA-256 dữ liệu khớp 3/3." if not skip_sha else "BỎ QUA SHA (chỉ khi mô phỏng)")

    rng = np.random.default_rng(seed)
    rows, pooled = [], {}
    for sym in SYMS:
        d, sets, piv, el = prepare(paths[sym])
        el_arr = el.values
        n = len(d)
        pidx = pivot_idx(d, piv, el)
        shifts = rng.integers(20, n - 20, size=n_iter)

        csv = f"{out}/{sym}_signals_2022_2025.csv"
        if os.path.exists(csv):
            c = pd.read_csv(csv, index_col=0, parse_dates=True)
            assert len(c) == len(d) and (c["top"].values == sets["A"][0].values).all() \
                and (c["bot"].values == sets["A"][1].values).all(), f"{sym}: tín hiệu A lệch file đã xuất"
            print(f"{sym}: tín hiệu A khớp {csv}")
        else:
            print(f"{sym}: không có {csv}, bỏ qua bước đối chiếu tín hiệu")

        for ver, (t, b) in sets.items():
            tab = match_pivots(d, t, b, piv, m=M, eligible=el, optimal=True)   # tham chiếu
            for typ, sig in (("H", t), ("L", b)):
                pi = pidx[typ]
                sa = sig.values
                real = hits(pi, sa, el_arr)
                if typ in tab.index.get_level_values(0):
                    sub = tab.loc[typ]
                    miss = int(sub.loc["bỏ sót", "n"]) if "bỏ sót" in sub.index else 0
                    assert int(sub["n"].sum()) == len(pi) and len(pi) - miss == real, \
                        f"{sym} {ver} {typ}: recall nhanh lệch match_pivots"
                nul = np.array([hits(pi, np.roll(sa, int(k)), el_arr) for k in shifts])
                key = (ver, typ)
                pooled.setdefault(key, [0, 0, np.zeros(n_iter, int)])
                pooled[key][0] += len(pi); pooled[key][1] += real; pooled[key][2] += nul
                rows.append(summarize(sym, ver, typ, len(pi), int((sa & el_arr).sum()), real, nul))
    for (ver, typ), (npv, real, nul) in pooled.items():
        rows.append(summarize("ALL", ver, typ, npv, np.nan, real, nul))
    res = pd.DataFrame(rows)
    res.to_csv(f"{out}/baseline_recall_2022_2025.csv", index=False)
    show = res[["sym", "ver", "loai", "n_pivot", "n_tin_hieu", "recall_thuc", "recall_ngau_nhien",
                "ngau_nhien_p2_5", "ngau_nhien_p97_5", "vuot_diem_pct", "p"]]
    print(show.round(3).to_string(index=False))
    return res


def summarize(sym, ver, typ, npv, nsig, real, nul):
    nul = np.asarray(nul)
    r = real / npv if npv else np.nan
    return dict(sym=sym, ver=ver, loai=typ, n_pivot=npv, n_tin_hieu=nsig, bat_duoc=real,
                recall_thuc=r, recall_ngau_nhien=nul.mean() / npv if npv else np.nan,
                ngau_nhien_p2_5=np.percentile(nul, 2.5) / npv if npv else np.nan,
                ngau_nhien_p97_5=np.percentile(nul, 97.5) / npv if npv else np.nan,
                vuot_diem_pct=100 * (r - nul.mean() / npv) if npv else np.nan,
                p=(1 + int((nul >= real).sum())) / (len(nul) + 1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=20261203)
    a = ap.parse_args()
    main(n_iter=a.n, seed=a.seed)
