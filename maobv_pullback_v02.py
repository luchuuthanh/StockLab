#!/usr/bin/env python3
"""
MAOBV-V02 (tham do): MACD vuot nguong o D1, xac nhan D2..DN, roi canh MUA LUI ve vung
SMA30(D1) den SMA30(D1)*(1+1.2%) (lenh gioi han).

Phu thuoc maobv_research.py (V01.1, khong sua) nam cung thu muc.

Chay:
  python maobv_pullback_v02.py --data-dir data --out-dir results --config maobv_v02_config.json

Quy uoc:
- D1 = phien dau tien MACD chuan hoa (MACD/close) > thr. Xac nhan = MACD > thr o D1..DN.
- Vung mua = [S, S*(1+1.2%)], S = SMA30 cua D1 (co dinh). Cua so cho W phien sau phien xac nhan.
  * mo cua thap hon S: huy (gia da mat SMA30)
  * mo cua trong vung: khop gia mo cua
  * mo cua cao hon vung, nhung gia thap cham dinh vung: khop o dinh vung (gia bi bi quan)
  * dong cua duoi S hoac MACD <= thr: huy lenh
- Doi chung: cung tin hieu nhung mua thi truong o gia mo cua phien sau xac nhan.
  Bao cao ca nhom khop, nhom khong khop (bo lo) de tranh thien lech.
- TRAIN chi dung du lieu truoc holdout; lenh chua du thoi gian quan sat bi loai (n_open_bo).
- Day la tham do. Chay tren ma da dung 2026 thi KHONG phai bang chung ngoai mau.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

import maobv_research as v1

VARIANTS = ["P0_MACD+xacnhan", "P1_P0+OBV", "P2_P1+nen+gom", "P3_P2+EMA100"]
MODES = ("ma3", "comp", "e7g3")
FIELDS = ["n_sig", "n_open_bo", "fill%", "n_fill", "win%", "mean%", "median%", "PF", "hold_tb", "MAE_tb%",
          "songlon%", "danhbat10%", "dist%", "mk_all%", "mk_filled%", "mk_miss%"]


# ------------------------------------------------------------------ du lieu
def data_check(df, limit):
    r = df["close"].pct_change()
    big = r.abs() > limit
    gaps = df["date"].diff().dt.days
    top = df.assign(move=r).loc[r.abs().nlargest(5).index, ["date", "move"]].sort_values("date")
    return {
        "rows": len(df),
        "n_move>limit": int(big.sum()),
        "n_move>15%": int((r.abs() > 0.15).sum()),
        "max_up%": round(100 * r.max(), 1),
        "max_down%": round(100 * r.min(), 1),
        "zero_vol_days": int((df["volume"] <= 0).sum()),
        "max_gap_days": int(gaps.max()) if len(gaps) > 1 else 0,
        "top5_moves": "; ".join(f"{x.date.date()}:{100 * x.move:+.1f}%" for x in top.itertuples()),
    }


# ------------------------------------------------------------ ung vien tin hieu
def context(d, P):
    c = d["close"]
    dd = c / c.rolling(P["corr_lb"]).max() - 1
    corr_ok = dd.rolling(P["base_win"]).min() <= -P["corr_dd"]
    base_len = (c / d["ma"] - 1).abs().le(P["base_band"]).rolling(P["base_win"]).sum()
    base_ok = base_len >= P["base_min"]
    near = (c / d["ema100"] - 1).abs() <= P["ema100_z"]
    was = (c / d["ema100"] - 1).rolling(P["ema100_below_lb"]).min() < 0
    crossed = v1.cross_up(c, d["ema100"]).rolling(10).max() > 0
    ema100_ok = (near & was) | crossed
    return (corr_ok.fillna(False).values, base_ok.fillna(False).values,
            ema100_ok.fillna(False).values)


def candidates(d, P, thr, N, ctx):
    n = len(d)
    m = (d["macd_n"] > thr).values
    ma = d["ma"].values
    cl = d["close"].values
    obv_ok = (d["obv"] > d["obv_ma"]).values
    corr_ok, base_ok, ema100_ok = ctx
    prev = np.concatenate([[False], m[:-1]])
    rows = []
    for i in np.flatnonzero(m & ~prev):
        k = i + N - 1
        if k >= n - 1 or i < P["warmup"] or np.isnan(ma[i]):
            continue
        if not m[i:k + 1].all():
            continue
        S = ma[i]
        if cl[k] < S:
            continue
        l1 = bool(obv_ok[k])
        l2 = l1 and bool(corr_ok[k]) and bool(base_ok[k])
        l3 = l2 and bool(ema100_ok[k])
        rows.append({"i": i, "k": k, "S": S, "lvl": [True, l1, l2, l3]})
    return rows


# --------------------------------------------------------------- khop va lenh
def try_fill(A, k, S, W, P, thr):
    n = A["n"]
    top, bot = S * (1 + P["zone_hi"]), S * (1 + P["zone_lo"])
    last = min(n, k + 1 + W)
    for t in range(k + 1, last):
        if A["o"][t] < bot:
            return ("cancel", None, None)
        if A["o"][t] <= top:
            return ("fill", t, A["o"][t])
        if A["l"][t] <= top:
            return ("fill", t, top)
        if A["c"][t] < bot or A["macd"][t] <= thr:
            return ("cancel", None, None)
    if k + W >= n - 1:
        return ("open", None, None)   # cua so chua het ma du lieu da het
    return ("cancel", None, None)


def trade_stats(A, e, px, P, ex, prefix):
    n = A["n"]
    out = {}
    for mode in MODES:
        s = ex[mode]
        j = None
        for t in range(e, min(n - 1, e + P["max_hold"])):
            if s[t]:
                j = t + 1
                break
        sig = j is not None
        if j is None:
            j = min(n - 1, e + P["max_hold"])
        closed = sig or (e + P["max_hold"] <= n - 1)
        exit_px = A["o"][j] if sig else A["c"][j]
        mfe = A["c"][e:j + 1].max() / px - 1
        out[f"{prefix}ret_{mode}"] = exit_px / px - 1 - P["cost"]
        out[f"{prefix}hold_{mode}"] = j - e
        out[f"{prefix}mfe_{mode}"] = mfe
        out[f"{prefix}mae_{mode}"] = A["l"][e:j + 1].min() / px - 1
        out[f"{prefix}big_{mode}"] = bool(mfe >= P["big_gain"] and j - e >= P["big_hold"])
        out[f"{prefix}closed_{mode}"] = bool(closed)
    end = min(n, e + 10)
    out[f"{prefix}shake10"] = bool(np.any(A["c"][e:end] < A["ma"][e:end]))
    return out


def empty_fill_stats():
    out = {"shake10": False}
    for mode in MODES:
        out.update({f"ret_{mode}": np.nan, f"hold_{mode}": np.nan, f"mfe_{mode}": np.nan,
                    f"mae_{mode}": np.nan, f"big_{mode}": False, f"closed_{mode}": False})
    return out


def run_ticker(d, P, tk, ma, thr_list, N_list, W_list):
    n = len(d)
    A = {"n": n, "o": d["open"].values, "l": d["low"].values, "c": d["close"].values,
         "ma": d["ma"].values, "macd": d["macd_n"].values}
    ex = {k: v.values for k, v in v1.exit_signals(d).items()}
    ctx = context(d, P)
    dates = d["date"].values
    rows = []
    for thr in thr_list:
        for N in N_list:
            cands = candidates(d, P, thr, N, ctx)
            for vi, vname in enumerate(VARIANTS):
                last, acc = -10**9, []
                for cd in cands:
                    if cd["lvl"][vi] and cd["i"] - last >= P["cooldown"]:
                        acc.append(cd)
                        last = cd["i"]
                for cd in acc:
                    k, S = cd["k"], cd["S"]
                    em = k + 1
                    mkt = trade_stats(A, em, A["o"][em], P, ex, "m") if em < n else {}
                    for W in W_list:
                        status, e, px = try_fill(A, k, S, W, P, thr)
                        row = {"ticker": tk, "ma": ma, "variant": vname, "N": N, "thr": thr, "W": W,
                               "d1_date": dates[cd["i"]], "confirm_date": dates[k], "status": status,
                               "S": S, "px": px if px is not None else np.nan,
                               "dist": (px / S - 1) if px is not None else np.nan,
                               "fill_after": (e - k) if e is not None else np.nan}
                        row.update(trade_stats(A, e, px, P, ex, "") if status == "fill" else empty_fill_stats())
                        for mode in MODES:
                            row[f"mclosed_{mode}"] = bool(mkt.get(f"mclosed_{mode}", False))
                            row[f"mret_{mode}"] = mkt.get(f"mret_{mode}", np.nan)
                        rows.append(row)
    return rows


# ------------------------------------------------------------------ tong hop
def summarize2(df, keys, mode):
    def agg(g):
        n_open = int((g["status"] == "open").sum())
        g = g[g["status"] != "open"]
        out = {k_: np.nan for k_ in FIELDS}
        out.update({"n_sig": len(g), "n_open_bo": n_open})
        if len(g) == 0:
            return pd.Series(out)
        out["fill%"] = round(100 * (g["status"] == "fill").mean(), 1)
        f = g[(g["status"] == "fill") & g[f"closed_{mode}"]]
        out["n_fill"] = len(f)
        if len(f):
            r = f[f"ret_{mode}"]
            gains, losses = r[r > 0].sum(), -r[r <= 0].sum()
            out.update({
                "win%": round(100 * (r > 0).mean(), 1), "mean%": round(100 * r.mean(), 2),
                "median%": round(100 * r.median(), 2),
                "PF": round(gains / losses, 2) if losses > 0 else np.nan,
                "hold_tb": round(f[f"hold_{mode}"].mean(), 1),
                "MAE_tb%": round(100 * f[f"mae_{mode}"].mean(), 1),
                "songlon%": round(100 * f[f"big_{mode}"].mean(), 1),
                "danhbat10%": round(100 * f["shake10"].mean(), 1),
                "dist%": round(100 * f["dist"].mean(), 2),
            })
        mk = g[g[f"mclosed_{mode}"]]

        def mm(x):
            return round(100 * x[f"mret_{mode}"].mean(), 2) if len(x) else np.nan
        out["mk_all%"] = mm(mk)
        out["mk_filled%"] = mm(mk[mk["status"] == "fill"])
        out["mk_miss%"] = mm(mk[mk["status"] == "cancel"])
        return pd.Series(out)
    out = df.groupby(keys).apply(agg, include_groups=False).reset_index()
    for c in ("n_sig", "n_open_bo", "n_fill"):
        if c in out:
            out[c] = out[c].fillna(0).astype(int)
    return out


def cut_analysis(d, P):
    """EMA7 cat xuong MA trong xu the tang: EMA7 o duoi MA bao lau, dau hieu nao tach hoi nhanh / gay that."""
    e7, ma = d["ema7"], d["ma"]
    ev = (e7 < ma) & (e7.shift(1) >= ma.shift(1)) & (d["macd_n"] > 0) & (d["close"] > ma * 0.97)
    below = (e7 < ma).values
    n = len(d)
    feats = {
        "obv_ok": (d["obv"] > d["obv_ma"]).values,
        "obv_rising": (d["obv_ma"] > d["obv_ma"].shift(5)).values,
        "macd_rising": (d["macd_n"] > d["macd_n"].shift(3)).values,
        "vol_low": (d["vol_ratio"] < 1.0).values,
        "above_ema100": (d["close"] > d["ema100"]).values,
        "gan_MA_3%": ((d["close"] / ma - 1).abs() <= 0.03).values,
    }
    rows = []
    for i in np.flatnonzero(ev.values):
        if i < P["warmup"]:
            continue
        k, cens = 0, True
        for t in range(i, min(n, i + P["pb_cap"])):
            if not below[t]:
                cens = False
                break
            k += 1
        row = {"date": d["date"].iloc[i], "dur": k, "data_end": bool(cens and i + P["pb_cap"] > n)}
        row.update({name: bool(arr[i]) for name, arr in feats.items()})
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", default="results_v02")
    ap.add_argument("--config", default="")
    ap.add_argument("--holdout-start", default="2026-01-01")
    ap.add_argument("--tickers", default="")
    ap.add_argument("--exclude", default="")
    ap.add_argument("--ma-list", default="30")
    ap.add_argument("--cost", type=float, default=0.004)
    ap.add_argument("--move-limit", type=float, default=0.071, help="bien do gia ngay: HOSE 7%%")
    ap.add_argument("--price-note", default="chua xac minh gia dieu chinh (Cophieu68)")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    if a.config:
        cfg = json.load(open(a.config))
        for k_, attr in (("tickers", "tickers"), ("exclude", "exclude"), ("holdout_start", "holdout_start"),
                         ("ma_list", "ma_list"), ("note", "note")):
            if k_ in cfg:
                setattr(a, attr, cfg[k_])

    P = dict(corr_lb=120, corr_dd=0.15, base_win=55, base_min=25, base_band=0.08, ema100_z=0.08,
             ema100_below_lb=30, cooldown=20, warmup=130, max_hold=250, big_gain=0.30, big_hold=60,
             cost=a.cost, pb_cap=80, zone_lo=0.0, zone_hi=0.012, W_list=[5, 10, 20], W_main=10,
             N_list=[1, 2, 3], thr_list=[0.0, 0.002])
    os.makedirs(a.out_dir, exist_ok=True)
    ho = pd.Timestamp(a.holdout_start)
    ma_list = [int(x) for x in str(a.ma_list).split(",")]
    with open(os.path.join(a.out_dir, "params.json"), "w") as fh:   # khoa tham so truoc khi mo phong
        json.dump({**P, "holdout_start": a.holdout_start, "ma_list": ma_list, "note": a.note,
                   "tickers": a.tickers, "exclude": a.exclude, "move_limit": a.move_limit}, fh, indent=2)

    want = {t.strip().upper() for t in a.tickers.split(",") if t.strip()}
    skip = {t.strip().upper() for t in a.exclude.split(",") if t.strip()}
    data, manifest, checks = {}, [], []
    for f in sorted(glob.glob(os.path.join(a.data_dir, "**", "*.csv"), recursive=True)):
        tk = os.path.splitext(os.path.basename(f))[0].upper()
        if (want and tk not in want) or tk in skip:
            continue
        try:
            df = v1.load_csv(f)
        except Exception as ex_:
            print(f"BO QUA {f}: {ex_}", file=sys.stderr)
            continue
        data[tk] = df
        manifest.append({"ticker": tk, "rows": len(df), "first": str(df["date"].iloc[0].date()),
                         "last": str(df["date"].iloc[-1].date()),
                         "buy_hold%": round(100 * (df["close"].iloc[-1] / df["close"].iloc[0] - 1), 1),
                         "price_adjustment": a.price_note})
        checks.append({"ticker": tk, **data_check(df, a.move_limit)})
    if not data:
        sys.exit("Khong doc duoc file CSV nao trong --data-dir")
    pd.DataFrame(manifest).to_csv(os.path.join(a.out_dir, "manifest.csv"), index=False)
    chk = pd.DataFrame(checks)
    chk.to_csv(os.path.join(a.out_dir, "data_check.csv"), index=False)

    all_rows, cut_all = [], []
    for tk, df in data.items():
        df_tr = df[df["date"] < ho].reset_index(drop=True)
        for ma in ma_list:
            for period, src in (("TRAIN", df_tr), ("OOS", df)):
                if len(src) < P["warmup"] + 50:
                    continue
                d = v1.add_indicators(src, ma)
                rows = run_ticker(d, P, tk, ma, P["thr_list"], P["N_list"], P["W_list"])
                if period == "OOS":
                    rows = [r for r in rows if pd.Timestamp(r["confirm_date"]) >= ho]
                for r in rows:
                    r["period"] = period
                all_rows += rows
                ca = cut_analysis(d, P)
                if len(ca):
                    if period == "OOS":
                        ca = ca[ca["date"] >= ho]
                    ca = ca.copy()
                    ca["ticker"], ca["period"] = tk, period
                    cut_all.append(ca)

    res = pd.DataFrame(all_rows)
    if res.empty:
        sys.exit("Khong co tin hieu nao; kiem tra du lieu hoac tham so")
    res.to_csv(os.path.join(a.out_dir, "signals_v02.csv"), index=False)

    rep = ["# MAOBV-V02 bao cao (tham do)\n",
           f"Holdout tu {a.holdout_start}. Chi phi khu hoi {a.cost:.2%}. Vung mua = SMA30(D1) den +{P['zone_hi']:.1%}.\n",
           f"Gia dieu chinh: {a.price_note}.\n",
           a.note + "\n" if a.note else "",
           "Doc nhu sau: n_sig = so tin hieu; fill% = ti le khop lenh; mean% = lai TB/lenh cua lenh KHOP; "
           "mk_filled% = lai neu mua thi truong cung cac tin hieu khop; mk_miss% = lai cua cac tin hieu KHONG khop "
           "(phan bi bo lo); mk_all% = mua thi truong tat ca tin hieu.\n",
           "n < 30 la it mau, khong ket luan. Lenh cung ma co the chong lan thoi gian.\n",
           "## Kiem tra du lieu gia (bien do ngay lon hon gioi han san)\n", v1.md_table(chk)]
    if (chk["n_move>limit"] > 0).any():
        rep.append("**CANH BAO: co phien bien dong vuot bien do san. Co the du lieu chua dieu chinh gia; "
                   "khong dung ket qua nay cho den khi xac minh.**\n")
    rep += ["## Du lieu\n", v1.md_table(pd.DataFrame(manifest))]

    cols = ["variant", "N", "thr", "n_sig", "fill%", "n_fill", "win%", "mean%", "PF", "hold_tb", "MAE_tb%",
            "songlon%", "danhbat10%", "dist%", "mk_filled%", "mk_miss%", "mk_all%", "n_open_bo"]
    keys = ["variant", "N", "thr", "W", "period"]
    for mode, label in (("ma3", "Thoat: dong cua duoi MA 3 phien lien tiep"),
                        ("comp", "Thoat: gia duoi MA + OBV duoi OBV_MA + MACD<0")):
        s = summarize2(res[res["ma"] == ma_list[0]], keys, mode)
        s.to_csv(os.path.join(a.out_dir, f"luoi_v02_{mode}.csv"), index=False)
        for per in ("TRAIN", "OOS"):
            sub = s[(s["period"] == per) & (s["W"] == P["W_main"])]
            sub = sub[[c for c in cols if c in sub.columns]]
            rep += [f"## {per} - W={P['W_main']} phien - {label}\n", v1.md_table(sub)]
    rep.append(f"Do nhay theo cua so cho W (5, 10, 20) nam trong luoi_v02_*.csv.\n")

    if cut_all:
        ca = pd.concat(cut_all)
        ca.to_csv(os.path.join(a.out_dir, "cut_events.csv"), index=False)
        ca = ca[~ca["data_end"]].copy()
        ca["nhom"] = pd.cut(ca["dur"], [-1, 3, 10, 20, 40, 1000], labels=["<=3", "4-10", "11-20", "21-40", ">40"])
        dist = ca.groupby(["period", "nhom"], observed=False).size().reset_index(name="n")
        dist["%"] = (100 * dist["n"] / dist.groupby("period")["n"].transform("sum")).round(1)
        rep += ["## EMA7 cat xuong MA trong xu the tang: so phien EMA7 nam duoi MA\n", v1.md_table(dist)]
        rows = []
        for per in ("TRAIN", "OOS"):
            for f in ["obv_ok", "obv_rising", "macd_rising", "vol_low", "above_ema100", "gan_MA_3%"]:
                for val in (True, False):
                    g = ca[(ca["period"] == per) & (ca[f] == val)]
                    if len(g):
                        rows.append({"period": per, "dau_hieu": f, "gia_tri": val, "n": len(g),
                                     "hoi_nhanh(<=3)%": round(100 * (g["dur"] <= 3).mean(), 1),
                                     "gay_that(>20)%": round(100 * (g["dur"] > 20).mean(), 1)})
        rep += ["### Dau hieu luc cat xuong\n", v1.md_table(pd.DataFrame(rows))]

    open(os.path.join(a.out_dir, "REPORT.md"), "w", encoding="utf-8").write("\n".join(rep))
    print(f"Xong: {len(res)} dong tin hieu, {len(data)} ma. Bao cao: {os.path.join(a.out_dir, 'REPORT.md')}")


if __name__ == "__main__":
    main()
