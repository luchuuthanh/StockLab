#!/usr/bin/env python3
"""
MAOBV-V01.1: nghien cuu mo hinh EMA7 / SMA30 / OBV / SMA30(OBV) / MACD>0 / EMA100.

Chay:
  python maobv_research.py --data-dir data --out-dir results --holdout-start 2026-01-01

Du lieu: moi ma 1 file CSV (ten file = ma), cot: date, open, high, low, close, volume
(chap nhan ten cot kieu Cophieu68: <Ticker>,<DTYYYYMMDD>,<Open>,<High>,<Low>,<Close>,<Volume>).

Quy uoc:
- Tin hieu tinh o gia dong cua phien t, khop o gia mo cua phien t+1.
- Chi mua (long only). Chi phi khu hoi mac dinh 0.4% (phi + thue ban).
- Moi so lieu deu in kem n. n < 30 la it mau, khong ket luan.
Script chi doc du lieu, chi ghi vao --out-dir.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

ALIASES = {
    "date": ["date", "ngay", "dtyyyymmdd", "time", "datetime"],
    "open": ["open", "mo"],
    "high": ["high", "cao"],
    "low": ["low", "thap"],
    "close": ["close", "dong", "price"],
    "volume": ["volume", "vol", "khoiluong", "kl"],
}
FWD = (10, 20, 40, 60)


# ----------------------------------------------------------------- du lieu
def load_csv(path):
    df = pd.read_csv(path)
    df.columns = [c.strip().lower().replace("<", "").replace(">", "") for c in df.columns]
    ren = {}
    for std, names in ALIASES.items():
        for c in df.columns:
            if c in names and std not in ren.values():
                ren[c] = std
                break
    df = df.rename(columns=ren)
    need = ["date", "open", "high", "low", "close", "volume"]
    miss = [c for c in need if c not in df.columns]
    if miss:
        raise ValueError(f"{path}: thieu cot {miss}; cot hien co {list(df.columns)}")
    s = df["date"]
    if pd.api.types.is_numeric_dtype(s):
        d = pd.to_datetime(s.astype(int).astype(str), format="%Y%m%d", errors="coerce")
    else:
        d = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
        if d.isna().mean() > 0.5:
            d = pd.to_datetime(s, dayfirst=True, errors="coerce")
    df["date"] = d
    df = df.dropna(subset=["date"] + need[1:]).sort_values("date").drop_duplicates("date")
    for c in need[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=need[1:])
    df = df[(df["close"] > 0) & (df["open"] > 0)]
    return df[need].reset_index(drop=True)


# ---------------------------------------------------------------- chi bao
def add_indicators(df, ma):
    d = df.copy()
    c = d["close"]
    d["ema7"] = c.ewm(span=7, adjust=False).mean()
    d["ma"] = c.rolling(ma).mean()
    d["ema100"] = c.ewm(span=100, adjust=False).mean()
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    d["macd_n"] = macd / c
    sign = np.sign(c.diff()).fillna(0)
    d["obv"] = (sign * d["volume"]).cumsum()
    d["obv_ma"] = d["obv"].rolling(30).mean()
    d["vol_ratio"] = d["volume"] / d["volume"].rolling(20).mean()
    return d


def cross_up(a, b):
    return (a > b) & (a.shift(1) <= b.shift(1))


def cooldown(trig, cd):
    out = np.zeros(len(trig), dtype=bool)
    last = -10**9
    for i in np.flatnonzero(trig.fillna(False).values):
        if i - last >= cd:
            out[i] = True
            last = i
    return pd.Series(out, index=trig.index)


def state_to_trigger(state):
    state = state.fillna(False)
    return state & ~state.shift(1, fill_value=False)


def build_signals(d, P):
    """Tra ve dict ten_bien_the -> Series bool (tin hieu o dong cua phien)."""
    c = d["close"]
    px_state = d["ema7"] > d["ma"]
    obv_state = d["obv"] > d["obv_ma"]
    macd_pos = d["macd_n"] > 0
    macd_hold = (d["macd_n"] > P["macd_eps"]).rolling(P["macd_hold"]).sum() == P["macd_hold"]

    dd = c / c.rolling(P["corr_lb"]).max() - 1
    corr_ok = dd.rolling(P["base_win"]).min() <= -P["corr_dd"]
    base_len = (c / d["ma"] - 1).abs().le(P["base_band"]).rolling(P["base_win"]).sum()
    base_ok = base_len >= P["base_min"]
    # E06: vung mua quanh EMA100 phai la di tu duoi len
    near100 = (c / d["ema100"] - 1).abs() <= P["ema100_z"]
    was_below100 = (c / d["ema100"] - 1).rolling(P["ema100_below_lb"]).min() < 0
    crossed100 = cross_up(c, d["ema100"]).rolling(10).max() > 0
    ema100_ok = (near100 & was_below100) | crossed100

    c_state = px_state & obv_state
    f_state = c_state & macd_hold
    g0_state = f_state & (c > d["ma"]) & corr_ok & base_ok
    g1_state = g0_state & ema100_ok

    cd = P["cooldown"]
    sig = {
        "A_EMA7xMA": cooldown(cross_up(d["ema7"], d["ma"]), cd),
        "B_OBVxOBVMA": cooldown(cross_up(d["obv"], d["obv_ma"]), cd),
        "C_A+B": cooldown(state_to_trigger(c_state), cd),
        "D_Across+Bfilter": cooldown(cross_up(d["ema7"], d["ma"]) & obv_state, cd),
        "E_C+MACD>0": cooldown(state_to_trigger(c_state & macd_pos), cd),
        "F_C+MACDloc": cooldown(state_to_trigger(f_state), cd),
        "G0_F+nen+gom": cooldown(state_to_trigger(g0_state), cd),
        "G1_G0+EMA100": cooldown(state_to_trigger(g1_state), cd),
        "BASE_moi5phien": pd.Series(np.arange(len(d)) % 5 == 0, index=d.index),
    }
    feats = pd.DataFrame({"base_len": base_len})
    return sig, feats


# ------------------------------------------------------------- mo phong lenh
def exit_signals(d):
    c = d["close"]
    below = c < d["ma"]
    return {
        "ma3": below.rolling(3).sum() == 3,
        "comp": below & (d["obv"] < d["obv_ma"]) & (d["macd_n"] < 0),
        "e7g3": (d["ema7"] < d["ma"]).rolling(4).sum() == 4,
    }


def simulate(d, sigs, feats, exits, P, ticker, variant, ma):
    n = len(d)
    o, h, lo, c = (d[k].values for k in ("open", "high", "low", "close"))
    ma_v = d["ma"].values
    high120 = d["close"].rolling(120).max().values
    dates = d["date"].values
    rows = []
    for i in np.flatnonzero(sigs.values):
        if i < P["warmup"] or i + 1 >= n:
            continue
        e = i + 1
        entry = o[e]
        row = {"ticker": ticker, "variant": variant, "ma": ma, "signal_date": dates[i],
               "entry": entry, "base_len": feats["base_len"].iloc[i]}
        for k in FWD:
            row[f"fwd{k}"] = c[i + k] / entry - 1 if i + k < n else np.nan
        seg = slice(e, min(n, e + 120))
        row["broke_prior_high"] = bool(c[seg].max() > high120[i]) if i + 120 < n else np.nan
        end10 = min(n, e + 10)
        row["shakeout10"] = bool(np.any(c[e:end10] < ma_v[e:end10]))
        for mode, sg in exits.items():
            s = sg.values
            j = None
            for t in range(e, min(n - 1, e + P["max_hold"])):
                if s[t]:
                    j = t + 1
                    break
            sig_exit = j is not None
            if j is None:
                j = min(n - 1, e + P["max_hold"])
            # E05: lenh chua du thoi gian quan sat cuoi du lieu -> danh dau open, khong tinh thong ke
            closed = sig_exit or (e + P["max_hold"] <= n - 1)
            row[f"closed_{mode}"] = bool(closed)
            exit_px = o[j] if sig_exit else c[j]
            row[f"ret_{mode}"] = exit_px / entry - 1 - P["cost"]
            row[f"hold_{mode}"] = j - e
            row[f"mfe_{mode}"] = c[e:j + 1].max() / entry - 1
            row[f"mae_{mode}"] = lo[e:j + 1].min() / entry - 1
            row[f"big_{mode}"] = bool(row[f"mfe_{mode}"] >= P["big_gain"] and row[f"hold_{mode}"] >= P["big_hold"])
        rows.append(row)
    return rows


# ------------------------------------------------------------------ tong hop
def summarize(trades, group_cols, mode):
    def agg(g):
        n_all = len(g)
        g = g[g[f"closed_{mode}"]]
        if len(g) == 0:
            return pd.Series({"n": 0, "n_open_bo": n_all})
        r = g[f"ret_{mode}"]
        gains, losses = r[r > 0].sum(), -r[r <= 0].sum()
        return pd.Series({
            "n": len(g),
            "n_open_bo": n_all - len(g),
            "win%": round(100 * (r > 0).mean(), 1),
            "mean%": round(100 * r.mean(), 2),
            "median%": round(100 * r.median(), 2),
            "PF": round(gains / losses, 2) if losses > 0 else np.nan,
            "hold_tb": round(g[f"hold_{mode}"].mean(), 1),
            "MFE_tb%": round(100 * g[f"mfe_{mode}"].mean(), 1),
            "MAE_tb%": round(100 * g[f"mae_{mode}"].mean(), 1),
            "songlon%": round(100 * g[f"big_{mode}"].mean(), 1),
            "vuotdinh%": round(100 * g["broke_prior_high"].dropna().astype(float).mean(), 1),
            "danhbat10%": round(100 * g["shakeout10"].mean(), 1),
            "fwd20%": round(100 * g["fwd20"].mean(), 2),
            "fwd60%": round(100 * g["fwd60"].mean(), 2),
        })
    out = trades.groupby(group_cols).apply(agg, include_groups=False).reset_index()
    out["n"] = out["n"].astype(int)
    return out


def pullback_analysis(d, P):
    """EMA7 cat xuong MA trong xu the tang: bao nhieu phien EMA7 nam duoi MA, dau hieu nao tach hoi nhanh/gay that."""
    e7, ma = d["ema7"], d["ma"]
    ev = (e7 < ma) & (e7.shift(1) >= ma.shift(1)) & (d["macd_n"] > 0) & (d["close"] > d["ma"] * 0.97)
    below = (e7 < ma).values
    n = len(d)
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
        rows.append({
            "date": d["date"].iloc[i], "dur": k, "censored": cens,
            "data_end": bool(cens and i + P["pb_cap"] > n),
            "obv_ok": bool(d["obv"].iloc[i] > d["obv_ma"].iloc[i]),
            "macd_pos": bool(d["macd_n"].iloc[i] > 0),
            "close_gt_ma": bool(d["close"].iloc[i] > d["ma"].iloc[i]),
            "vol_low": bool(d["vol_ratio"].iloc[i] < 1.0),
            "above_ema100": bool(d["close"].iloc[i] > d["ema100"].iloc[i]),
        })
    return pd.DataFrame(rows)


def macd_duration(d, P):
    """Gia thuyet: MACD tren 0 cang lau thi xu huong cang keo dai.
    Chi lay cac moc (so phien lien tiep tren 0 = k) de tranh nhin lai gia tao."""
    pos = (d["macd_n"] > 0).values
    cnt = np.zeros(len(d), dtype=int)
    for i in range(len(d)):
        cnt[i] = (cnt[i - 1] + 1 if i else 1) if pos[i] else 0
    c = d["close"].values
    rows = []
    for k in P["milestones"]:
        for i in np.flatnonzero(cnt == k):
            if i < P["warmup"] or i + 20 >= len(d):
                continue
            rows.append({"date": d["date"].iloc[i], "k": k, "fwd10": c[i + 10] / c[i] - 1, "fwd20": c[i + 20] / c[i] - 1,
                         "still10": bool(pos[i + 10]), "still20": bool(pos[i + 20])})
    return pd.DataFrame(rows)


def md_table(df):
    if df is None or len(df) == 0:
        return "(khong co du lieu)\n"
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join("" if (isinstance(v, float) and np.isnan(v)) else str(v) for v in r.values) + " |")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--holdout-start", default="2026-01-01")
    ap.add_argument("--tickers", default="", help="vd FPT,GAS,HPG; de trong = tat ca file")
    ap.add_argument("--exclude", default="", help="vd VCB")
    ap.add_argument("--ma-list", default="20,25,30,40")
    ap.add_argument("--cost", type=float, default=0.004)
    ap.add_argument("--price-note", default="chua xac minh gia dieu chinh (Cophieu68)")
    a = ap.parse_args()

    P = dict(macd_eps=0.002, macd_hold=3, corr_lb=120, corr_dd=0.15, base_win=55, base_min=25,
             base_band=0.08, ema100_z=0.08, ema100_below_lb=30, cooldown=20, warmup=130, max_hold=250,
             big_gain=0.30, big_hold=60, cost=a.cost, pb_cap=80, milestones=[1, 3, 5, 10, 20, 30, 45])
    os.makedirs(a.out_dir, exist_ok=True)

    files = sorted(glob.glob(os.path.join(a.data_dir, "**", "*.csv"), recursive=True))
    want = {t.strip().upper() for t in a.tickers.split(",") if t.strip()}
    skip = {t.strip().upper() for t in a.exclude.split(",") if t.strip()}
    data, manifest = {}, []
    for f in files:
        tk = os.path.splitext(os.path.basename(f))[0].upper()
        if (want and tk not in want) or tk in skip:
            continue
        try:
            df = load_csv(f)
        except Exception as ex:
            print(f"BO QUA {f}: {ex}", file=sys.stderr)
            continue
        data[tk] = df
        manifest.append({"ticker": tk, "file": os.path.relpath(f, a.data_dir), "rows": len(df),
                         "first": str(df["date"].iloc[0].date()), "last": str(df["date"].iloc[-1].date()),
                         "buy_hold%": round(100 * (df["close"].iloc[-1] / df["close"].iloc[0] - 1), 1),
                         "price_adjustment": a.price_note})
    if not data:
        sys.exit("Khong doc duoc file CSV nao trong --data-dir")
    pd.DataFrame(manifest).to_csv(os.path.join(a.out_dir, "manifest.csv"), index=False)

    ho = pd.Timestamp(a.holdout_start)
    ma_list = [int(x) for x in a.ma_list.split(",")]
    # E01: khoa tham so TRUOC khi mo phong
    with open(os.path.join(a.out_dir, "params.json"), "w") as fh:
        json.dump({**P, "holdout_start": a.holdout_start, "ma_list": ma_list,
                   "tickers": sorted(data), "exclude": sorted(skip)}, fh, indent=2)

    all_rows, pb_all, md_all = [], [], []
    for tk, df in data.items():
        df_tr = df[df["date"] < ho].reset_index(drop=True)  # E02: TRAIN khong duoc dung gia tu holdout tro di
        for ma in ma_list:
            for period, src in (("TRAIN", df_tr), ("OOS", df)):
                if len(src) < P["warmup"] + 50:
                    continue
                d = add_indicators(src, ma)
                sigs, feats = build_signals(d, P)
                exits = exit_signals(d)
                for v, s in sigs.items():
                    rows = simulate(d, s, feats, exits, P, tk, v, ma)
                    if period == "OOS":
                        rows = [r for r in rows if pd.Timestamp(r["signal_date"]) >= ho]
                    for r in rows:
                        r["period"] = period
                    all_rows += rows
                if ma == 30:
                    for frame, store in ((pullback_analysis(d, P), pb_all), (macd_duration(d, P), md_all)):
                        if len(frame):
                            if period == "OOS":
                                frame = frame[frame["date"] >= ho]
                            frame = frame.copy()
                            frame["ticker"], frame["period"] = tk, period
                            store.append(frame)

    trades = pd.DataFrame(all_rows)
    if trades.empty:
        sys.exit("Khong co lenh nao; kiem tra du lieu hoac tham so")
    trades.to_csv(os.path.join(a.out_dir, "trades.csv"), index=False)

    rep = ["# MAOBV-V01.1 bao cao\n",
           f"Holdout tu {a.holdout_start}. Chi phi khu hoi {a.cost:.2%}. Khop gia mo phien sau tin hieu.\n",
           f"Gia dieu chinh: {a.price_note}.\n",
           "TRAIN chi dung du lieu truoc holdout. Lenh chua du thoi gian quan sat bi loai khoi thong ke (cot n_open_bo).\n",
           "n < 30 la it mau, khong ket luan. Cac lenh trong cung ma co the chong lan thoi gian.\n",
           "## Du lieu\n", md_table(pd.DataFrame(manifest))]

    t30 = trades[trades["ma"] == 30]
    for mode, label in (("ma3", "Thoat: dong cua duoi MA 3 phien lien tiep"),
                        ("e7g3", "Thoat: EMA7 duoi MA qua 3 phien"),
                        ("comp", "Thoat: gia duoi MA + OBV duoi OBV_MA + MACD<0")):
        s_ = summarize(t30, ["variant", "period"], mode)
        s_.to_csv(os.path.join(a.out_dir, f"bien_the_{mode}.csv"), index=False)
        rep += [f"## Cac bien the (MA30) - {label}\n", md_table(s_)]

    s_ = summarize(trades[trades["variant"].isin(["C_A+B", "G0_F+nen+gom", "G1_G0+EMA100"])],
                   ["variant", "ma", "period"], "ma3")
    s_.to_csv(os.path.join(a.out_dir, "so_sanh_ma.csv"), index=False)
    rep += ["## So sanh SMA20/25/30/40 (thoat ma3)\n", "Xem cot danhbat10% (bi danh bat trong 10 phien dau) va songlon%.\n", md_table(s_)]

    g = t30[t30["variant"].isin(["G0_F+nen+gom", "G1_G0+EMA100"])].copy()
    g["nhom_nen"] = pd.cut(g["base_len"], [0, 34, 44, 100], labels=["25-34", "35-44", "45+"])
    sb = summarize(g.dropna(subset=["nhom_nen"]), ["variant", "nhom_nen", "period"], "ma3")
    sb.to_csv(os.path.join(a.out_dir, "nhom_do_dai_nen.csv"), index=False)
    rep += ["## Theo do dai vung gom (base_len)\n", md_table(sb)]

    if pb_all:
        pb = pd.concat(pb_all)
        pb.to_csv(os.path.join(a.out_dir, "pullback_events.csv"), index=False)
        pb = pb[~pb["data_end"]].copy()   # E05: bo cac nhip bi cat cut boi het du lieu
        pb["nhom"] = pd.cut(pb["dur"], [-1, 3, 10, 20, 40, 1000], labels=["<=3", "4-10", "11-20", "21-40", ">40"])
        rep.append("## Nhip EMA7 cat xuong MA30 trong xu the tang: EMA7 nam duoi MA bao lau\n")
        dist = pb.groupby(["period", "nhom"], observed=False).size().reset_index(name="n")
        dist["%"] = (100 * dist["n"] / dist.groupby("period")["n"].transform("sum")).round(1)
        rep.append(md_table(dist))
        rows = []
        for per in ("TRAIN", "OOS"):
            for f in ["obv_ok", "macd_pos", "close_gt_ma", "vol_low", "above_ema100"]:
                for val in (True, False):
                    g2 = pb[(pb["period"] == per) & (pb[f] == val)]
                    if len(g2):
                        rows.append({"period": per, "dau_hieu": f, "gia_tri": val, "n": len(g2),
                                     "hoi_nhanh(<=3)%": round(100 * (g2["dur"] <= 3).mean(), 1),
                                     "gay_that(>20)%": round(100 * (g2["dur"] > 20).mean(), 1)})
        rep += ["### Dau hieu luc cat xuong co tach duoc hoi nhanh / gay that khong\n", md_table(pd.DataFrame(rows))]

    if md_all:
        m = pd.concat(md_all)
        sm = m.groupby(["period", "k"]).agg(n=("fwd10", "size"), fwd10=("fwd10", "mean"), fwd20=("fwd20", "mean"),
                                            P10=("still10", "mean"), P20=("still20", "mean")).reset_index()
        for col in ["fwd10", "fwd20", "P10", "P20"]:
            sm[col] = (100 * sm[col]).round(1)
        sm = sm.rename(columns={"k": "da_tren0_k_phien", "fwd10": "fwd10%", "fwd20": "fwd20%",
                                "P10": "con_tren0_sau10%", "P20": "con_tren0_sau20%"})
        rep += ["## MACD tren 0 cang lau co keo dai hon khong (chi lay moc k, khong nhin lai)\n", md_table(sm)]

    open(os.path.join(a.out_dir, "REPORT.md"), "w", encoding="utf-8").write("\n".join(rep))
    print(f"Xong: {len(trades)} lenh, {len(data)} ma. Bao cao: {os.path.join(a.out_dir, 'REPORT.md')}")


if __name__ == "__main__":
    main()
