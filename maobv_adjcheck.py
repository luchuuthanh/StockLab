#!/usr/bin/env python3
"""DATA-CHECK-ADJ-01: doi chieu gia dong cua trong ZIP 32 ma voi nguon thu hai
(gia goc + gia dieu chinh). CHI DOC. Khong tin hieu, khong loi nhuan, khong sua du lieu goc.
Nguon khong truy cap duoc thi ghi 'CHUA_KIEM_CHUNG', khong dien so thieu."""
import argparse, hashlib, io, json, os, sys, time, zipfile
import urllib.request, urllib.error
import numpy as np, pandas as pd
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maobv_research import load_csv

BAND = 0.071      # bien do san HOSE + du phong
EVT = 0.003       # nguong doi he so k (0,3%)
TOL = 0.005       # sai so cho phep khi so gia (0,5%)
OKFRAC = 0.98     # ty le ngay khop toi thieu
UA = {"User-Agent": "Mozilla/5.0 (research data-check)", "Accept": "application/json"}
HDR_CURL = {"User-Agent": "curl/8.5.0", "Accept": "*/*"}
FINFO_DEAD = [False]

def sha_bytes(b): return hashlib.sha256(b).hexdigest()

def http_get(url, probe, tag, retries=2, timeout=40, headers=None):
    last = ""
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers or UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
                probe.append(dict(source=tag, url=url, status=r.status, error="", bytes=len(b), sha256=sha_bytes(b)))
                return b
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (400, 401, 403, 404): break
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(1.5)
    probe.append(dict(source=tag, url=url, status="", error=last, bytes=0, sha256=""))
    return None

def fetch_vnd(tkr, d0, d1, probe):
    """VNDIRECT finfo: close (gia goc) + adClose (gia dieu chinh)."""
    q = f"code:{tkr}~date:gte:{d0}~date:lte:{d1}"
    url = f"https://finfo-api.vndirect.com.vn/v4/stock_prices?sort=date&q={q}&size=3000&page=1"
    if FINFO_DEAD[0]:
        probe.append(dict(source="VNDIRECT_finfo", url=url, status="", error="BO_QUA: finfo da timeout o ma truoc", bytes=0, sha256="")); return None
    b = http_get(url, probe, "VNDIRECT_finfo", retries=0, timeout=12)
    if not b:
        if "timed out" in probe[-1]["error"] or "Timeout" in probe[-1]["error"]: FINFO_DEAD[0] = True
        return None
    try:
        js = json.loads(b)
        rows = js.get("data", [])
        df = pd.DataFrame(rows)
        df = df.rename(columns={"adClose": "adclose"})
        if not {"date", "close", "adclose"} <= set(df.columns): return None
        df["date"] = pd.to_datetime(df["date"])
        df = df[["date", "close", "adclose"]].astype({"close": float, "adclose": float})
        return df.sort_values("date").drop_duplicates("date").reset_index(drop=True), b
    except Exception as e:
        probe.append(dict(source="VNDIRECT_finfo", url=url, status="parse", error=str(e), bytes=len(b), sha256=sha_bytes(b)))
        return None

def _dchart_json(b):
    js = json.loads(b)
    if js.get("s") != "ok": raise ValueError("trang thai " + str(js.get("s")))
    return pd.DataFrame({"date": pd.to_datetime(js["t"], unit="s").normalize(), "c": js["c"]})

def fetch_dchart(tkr, d0, d1, probe):
    """VNDIRECT dchart: 1 chuoi gia dong cua (3 chu so thap phan => nhieu kha nang la gia dieu chinh).
    Thu ca khoang; neu loi (vd HTTP 406) thi cat theo nam. Moi yeu cau deu ghi vao probe."""
    t0 = int(pd.Timestamp(d0).timestamp()); t1 = int(pd.Timestamp(d1).timestamp()) + 86400
    base = f"https://dchart-api.vndirect.com.vn/dchart/history?symbol={tkr}&resolution=D"
    b = http_get(f"{base}&from={t0}&to={t1}", probe, "VNDIRECT_dchart", retries=1, headers=HDR_CURL)
    parts, raws = [], []
    try:
        if b: parts.append(_dchart_json(b)); raws.append(b)
    except Exception as e:
        probe.append(dict(source="VNDIRECT_dchart", url="parse-full", status="parse", error=str(e), bytes=len(b), sha256=sha_bytes(b))); parts, raws = [], []
    if not parts:
        a = t0
        while a < t1:
            z = min(a + 365 * 86400, t1)
            bb = http_get(f"{base}&from={a}&to={z}", probe, "VNDIRECT_dchart_chunk", retries=1, headers=HDR_CURL)
            if not bb: return None
            try: parts.append(_dchart_json(bb)); raws.append(bb)
            except Exception as e:
                probe.append(dict(source="VNDIRECT_dchart_chunk", url="parse", status="parse", error=str(e), bytes=len(bb), sha256=sha_bytes(bb))); return None
            a = z; time.sleep(0.2)
    df = pd.concat(parts).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    return df, b"\n".join(raws)

def snap_scale(m):
    """Don vi gia lech nhau boi luy thua 1000 (1, 1000, 0.001). Cho phep he so dieu chinh den ~x2."""
    if not (m > 0) or not np.isfinite(m): return None
    s = 10 ** (3 * round(np.log10(m) / 3))
    return s if 0.5 <= m / s <= 2.0 and s in (1.0, 1000.0, 0.001) else None

def frac(ours, ref, scale):
    return float((np.abs(ours / (ref * scale) - 1) <= TOL).mean())

def analyse(tkr, ours, fv, fd, probe_all):
    row = dict(ticker=tkr, n_ours=len(ours), n_vnd=0, n_dchart=0, n_common=0, scale="",
               match_raw=np.nan, match_adj=np.nan, match_dchart=np.nan, n_events=0, verdict="")
    events, src_rows = [], None
    if fv is not None:
        v = fv[0]; row["n_vnd"] = len(v)
        m = ours.merge(v, on="date", how="inner", suffixes=("", "_v"))
        row["n_common"] = len(m)
        if len(m) >= 50:
            s = snap_scale(float(np.median(m["close"] / m["close_v"])))
            row["scale"] = "" if s is None else s
            if s is not None:
                row["match_raw"] = frac(m["close"], m["close_v"], s)
                row["match_adj"] = frac(m["close"], m["adclose"], s)
                f = (m["close_v"] / m["adclose"]).values
                for i in range(1, len(m)):
                    ch = f[i] / f[i - 1] - 1
                    if abs(ch) > EVT:
                        events.append(dict(ticker=tkr, date=m["date"].iloc[i].date(), k_truoc=f[i - 1], k_sau=f[i], doi_he_so=ch))
                row["n_events"] = len(events)
            src_rows = m
    if fd is not None:
        d = fd[0]; row["n_dchart"] = len(d)
        m = ours.merge(d, on="date", how="inner")
        if len(m) >= 50:
            s = snap_scale(float(np.median(m["close"] / m["c"])))
            if s is not None:
                row["match_dchart"] = frac(m["close"], m["c"], s)
                if fv is None:
                    row["n_common"] = len(m); row["scale"] = s
                    q = (m["close"] / (m["c"] * s)).values
                    for i in range(1, len(m)):
                        ch = q[i] / q[i - 1] - 1
                        if abs(ch) > EVT:
                            events.append(dict(ticker=tkr, date=m["date"].iloc[i].date(), k_truoc=q[i - 1], k_sau=q[i], doi_he_so=ch))
                    row["n_events"] = len(events)
    # ket luan
    if fv is None and fd is None:
        row["verdict"] = "CHUA_KIEM_CHUNG_LOI_MANG"
    elif fv is None:
        if row["scale"] == "" or row["n_common"] < 0.9 * len(ours): row["verdict"] = "DCHART_KHONG_DU_NGAY_HOAC_KHONG_RA_TY_LE"
        elif row["n_events"] > 0: row["verdict"] = "CO_SU_KIEN_THEO_DCHART"
        elif row["match_dchart"] >= OKFRAC: row["verdict"] = "KHOP_DCHART_KHONG_SU_KIEN_(CAN_XAC_NHAN_DCHART_LA_GIA_DIEU_CHINH)"
        else: row["verdict"] = "KHONG_KHOP_DCHART_CAN_XEM"
    elif row["scale"] == "" or row["n_common"] < 0.9 * len(ours):
        row["verdict"] = "KHONG_DU_NGAY_HOAC_KHONG_RA_TY_LE"
    else:
        raw_ok = row["match_raw"] >= OKFRAC; adj_ok = row["match_adj"] >= OKFRAC
        if raw_ok and adj_ok and row["n_events"] == 0: row["verdict"] = "SACH_KHONG_CO_SU_KIEN"
        elif raw_ok and row["n_events"] > 0: row["verdict"] = "CHUA_DIEU_CHINH_CO_SU_KIEN"
        elif adj_ok and not raw_ok: row["verdict"] = "DA_DIEU_CHINH"
        else: row["verdict"] = "KHONG_KHOP_CAN_XEM"
    return row, events, src_rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="maobv_adjcheck_config.json")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--no-network", action="store_true")
    ap.add_argument("--suffix", default="", help="chi doc file ket thuc bang hau to nay, vd -raw.csv")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    cfg = json.load(open(a.config)); out = a.out_dir; os.makedirs(out + "/raw_src", exist_ok=True)
    raw = open(cfg["zip_path"], "rb").read(); h = sha_bytes(raw)
    if h != cfg["zip_sha256"]:
        print("HASH KHONG KHOP", h); sys.exit(2)
    zf = zipfile.ZipFile(io.BytesIO(raw)); names = [n for n in zf.namelist() if n.lower().endswith(a.suffix.lower() or ".csv")]
    data, listing = {}, []
    for n in names:
        tkr = os.path.splitext(os.path.basename(n))[0].upper().split("_")[0].split(".")[0].split("-")[0]
        try:
            df = load_csv(io.BytesIO(zf.read(n)))[["date", "close"]].reset_index(drop=True)
            if len(df) < 200: raise ValueError(f"chi {len(df)} dong")
            if tkr in data:
                print("LOI: trung ten ma", tkr, "-> dung --suffix de chon dung loai file"); sys.exit(4)
            data[tkr] = df; listing.append(dict(file=n, dung="GIA", ticker=tkr, rows=len(df), ghi_chu=""))
        except Exception as e:
            cols = ""
            try: cols = "|".join(pd.read_csv(io.BytesIO(zf.read(n)), nrows=1).columns)
            except Exception: pass
            listing.append(dict(file=n, dung="BO_QUA", ticker="", rows="", ghi_chu=f"{str(e)[:120]} cot={cols}"))
    pd.DataFrame(listing).to_csv(out + "/zip_listing.csv", index=False)
    print("Tong CSV:", len(names), "| file gia:", len(data), "| bo qua:", len(names) - len(data))
    print("Ma doc duoc:", sorted(data))
    if not data:
        print("KHONG co file gia hop le"); sys.exit(3)
    probe, rows, evs, a17 = [], [], [], []
    for tkr in sorted(data):
        o = data[tkr]; d0 = str(o["date"].min().date()); d1 = str(o["date"].max().date())
        fv = fd = None
        if not a.no_network:
            fv = fetch_vnd(tkr, d0, d1, probe)
            if fv: open(f"{out}/raw_src/{tkr}_vnd.json", "wb").write(fv[1])
            fd = fetch_dchart(tkr, d0, d1, probe)
            if fd: open(f"{out}/raw_src/{tkr}_dchart.json", "wb").write(fd[1])
            time.sleep(0.4)
        row, ev, m = analyse(tkr, o, fv, fd, probe)
        rows.append(row); evs += ev
        # phien vuot bien: tinh tu du lieu cua ta, khong gan cung
        r = o["close"].pct_change()
        for i in o.index[r.abs() > BAND]:
            rec = dict(ticker=tkr, date=o["date"][i].date(), r_ours=r[i], close_ours=o["close"][i], close_prev_ours=o["close"][i - 1],
                       src_close="", src_adclose="", src_dchart="", ket_luan="")
            if m is not None:
                x = m[m["date"] == o["date"][i]]
                if len(x):
                    s = snap_scale(float(np.median(m["close"] / m["close_v"])))
                    rec["src_close"] = float(x["close_v"].iloc[0]) * (s or 1); rec["src_adclose"] = float(x["adclose"].iloc[0]) * (s or 1)
                    ok = abs(o["close"][i] / rec["src_close"] - 1) <= TOL
                    rec["ket_luan"] = "NGUON_XAC_NHAN_GIA_THAT" if ok else "NGUON_KHAC_GIA_CUA_TA_(GIA_LOI)"
            if fd is not None and not rec["ket_luan"]:
                x = fd[0][fd[0]["date"] == o["date"][i]]
                if len(x):
                    s = snap_scale(float(np.median(o.merge(fd[0], on="date")["close"] / o.merge(fd[0], on="date")["c"])) ) or 1
                    rec["src_dchart"] = float(x["c"].iloc[0]) * s
                    rec["ket_luan"] = ("DCHART_XAC_NHAN" if abs(o["close"][i] / rec["src_dchart"] - 1) <= TOL else "DCHART_KHAC_GIA_CUA_TA")
            if not rec["ket_luan"]: rec["ket_luan"] = "CHUA_KIEM_CHUNG"
            a17.append(rec)
    pd.DataFrame(rows).to_csv(out + "/adj_check.csv", index=False)
    pd.DataFrame(evs, columns=["ticker", "date", "k_truoc", "k_sau", "doi_he_so"]).to_csv(out + "/events.csv", index=False)
    pd.DataFrame(a17).to_csv(out + "/anomaly17.csv", index=False)
    pd.DataFrame(probe).to_csv(out + "/probe.csv", index=False)
    R = pd.DataFrame(rows); vc = R["verdict"].value_counts()
    L = ["# DATA-CHECK-ADJ-01 - BAO CAO", "", f"Thoi diem chay (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
         f"ZIP SHA-256: {h} (khop cau hinh)", f"Loai file doc: suffix='{a.suffix}' {a.label}", f"So ma: {len(R)}; so phien vuot bien {BAND:.1%} trong du lieu cua ta: {len(a17)}", "",
         "Chi doc. Khong tin hieu, khong loi nhuan, khong sua du lieu goc. Endpoint nguon chua duoc xac minh truoc khi chay: xem probe.csv.", "",
         "## Ket luan theo ma"] + [f"- {k}: {v}" for k, v in vc.items()] + ["", "| Ma | Ket luan | khop goc | khop DC | khop dchart | su kien |", "|---|---|---|---|---|---|"]
    for _, x in R.iterrows():
        f3 = lambda v: "-" if pd.isna(v) else f"{v:.3f}"
        L.append(f"| {x.ticker} | {x.verdict} | {f3(x.match_raw)} | {f3(x.match_adj)} | {f3(x.match_dchart)} | {x.n_events} |")
    ok = int((pd.DataFrame(probe)["status"] == 200).sum()) if probe else 0
    L += ["", f"Yeu cau nguon thanh cong: {ok}/{len(probe)} (chi tiet probe.csv)", "",
          "Neu chi co dchart: ket qua chi dung neu dchart la gia DIEU CHINH; can doi chieu tay 1 ma co su kien da biet.", "Quy uoc: CHUA_KIEM_CHUNG_LOI_MANG la loi mang/nguon, KHONG phai ket luan ve du lieu; khong loai ma vi ly do nay."]
    open(out + "/REPORT.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))

if __name__ == "__main__":
    main()
