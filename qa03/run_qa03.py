"""TB-QA03: chạy kiểm định TOPBOT-V01 trên dữ liệu đóng băng. Không gọi mạng, không sửa dữ liệu gốc."""
import glob, hashlib, json, os, sys
import numpy as np
import pandas as pd
from topbot_qa import *

OUT, HOLD = "qa03/out", "qa03/holdout"
SYMS = ["FPT", "GAS", "HPG"]
H, M = 10, 5


def load(path):
    d = pd.read_csv(path)
    d.columns = [c.strip().lower() for c in d.columns]
    dc = next(c for c in ("date", "time", "ngay") if c in d.columns)
    d[dc] = pd.to_datetime(d[dc])
    d = d.set_index(dc).sort_index()
    d.index.name = "date"
    return d[["open", "high", "low", "close", "volume"]]


def main(raw_dir="qa03/data_raw", manifest="qa03/manifest.json", skip_sha=False):
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(HOLD, exist_ok=True)
    man = json.load(open(manifest))
    paths = {os.path.basename(p)[:-4]: p for p in glob.glob(f"{raw_dir}/**/*.csv", recursive=True)}
    for sym in SYMS:
        if sym not in paths:
            sys.exit(f"thiếu {sym}.csv trong artifact")
        if not skip_sha:
            got = hashlib.sha256(open(paths[sym], "rb").read()).hexdigest()
            if got != man["sha256"][sym]:
                sys.exit(f"{sym}: SHA-256 không khớp bản gốc ({got})")
    print("SHA-256 khớp cả 3 mã, tiếp tục." if not skip_sha else "BỎ QUA SHA (chỉ dùng khi thử mô phỏng)")

    for sym in SYMS:
        df = load(paths[sym])
        df = df[~df.index.duplicated()]
        df = df[df.volume > 0]
        n_look = lookahead_test(df)
        print(f"{sym}: lookahead đã kiểm {n_look} lượt, không lệch")

        s = topbot_score(df)
        df = df.loc[s.index]
        top, bot = topbot_signals(s)
        r = rsi(df.close)
        sets = {"A": (top, bot),
                "B": (thin(top), thin(bot)),
                "C": (thin(top, mode="cooldown"), thin(bot, mode="cooldown")),
                "RSI14": ((r.shift() >= 70) & (r < 70), (r.shift() <= 30) & (r > 30))}
        liq = df.volume.rolling(10).mean() > 50_000                      # bộ lọc đã duyệt
        gtgd10 = (df.volume * df.close).rolling(10).mean()                # đơn vị nguồn, chưa nhân hệ số
        khoa = df.high == df.low
        sig = pd.DataFrame({"score": s, "top": top, "bot": bot, "khoa_tran_san": khoa,
                            "kl_tb10": df.volume.rolling(10).mean(),
                            "gtgd_tb10_donvi_nguon": gtgd10})

        # ---- giai đoạn chọn lọc: CHỈ dùng dữ liệu <= 2025, kể cả pivot ----
        sel_ix = df.index[df.index.year <= 2025]
        d_sel = df.loc[sel_ix]
        sets_sel = {k: (t.loc[sel_ix], b.loc[sel_ix]) for k, (t, b) in sets.items()}
        liq_sel = liq.loc[sel_ix]
        sig.loc[sel_ix].to_csv(f"{OUT}/{sym}_signals_2022_2025.csv")
        sig[sig.index.year >= 2026].to_csv(f"{HOLD}/{sym}_signals_2026.csv")

        piv_sel = swing_points(d_sel, n=3, k=2.0)                         # không thấy 2026
        k_sel = khoa.loc[sel_ix]
        print(sym, "[2022-2025] phiên khóa trần/sàn:", int(k_sel.sum()),
              "| tín hiệu A đỉnh trùng ngày khóa:", int((sets_sel["A"][0] & k_sel).sum()),
              "| đáy:", int((sets_sel["A"][1] & k_sel).sum()))

        rows = []
        for name, (t, b) in sets_sel.items():
            for y in range(2022, 2026):
                el = liq_sel & year_mask(d_sel, y, y, H)
                ev = evaluate(d_sel, t, b, H=H, eligible=el).reset_index()
                ev["sym"], ev["ver"], ev["year"] = sym, name, y
                rows.append(ev)
        pd.concat(rows).to_csv(f"{OUT}/{sym}_evaluate_2022_2025.csv", index=False)

        el = liq_sel & year_mask(d_sel, 2022, 2025, M)
        tabs = {name: match_pivots(d_sel, t, b, piv_sel, m=M, eligible=el, optimal=True)
                for name, (t, b) in sets_sel.items() if name != "RSI14"}
        pd.concat(tabs).to_csv(f"{OUT}/{sym}_pivots_2022_2025.csv")
        match_pivots(d_sel, *sets_sel["A"], piv_sel, m=M, eligible=el, optimal=False
                     ).to_csv(f"{OUT}/{sym}_pivots_sequential_A_2022_2025.csv")

        s_all = pd.concat(rows)
        print(s_all[s_all.ver.isin(["A", "RSI14"])].groupby(["ver", "side"])["n"].sum())

        # ---- holdout 2026: dùng toàn bộ lịch sử làm khởi tạo, ghi riêng ----
        hrows = []
        for name, (t, b) in sets.items():
            el26 = liq & year_mask(df, 2026, 2026, H)
            ev = evaluate(df, t, b, H=H, eligible=el26).reset_index()
            ev["sym"], ev["ver"], ev["year"] = sym, name, 2026
            hrows.append(ev)
        pd.concat(hrows).to_csv(f"{HOLD}/{sym}_evaluate_2026.csv", index=False)
        piv_all = swing_points(df, n=3, k=2.0)
        el26p = liq & year_mask(df, 2026, 2026, M)
        pd.concat({name: match_pivots(df, t, b, piv_all, m=M, eligible=el26p, optimal=True)
                   for name, (t, b) in sets.items() if name != "RSI14"}
                  ).to_csv(f"{HOLD}/{sym}_pivots_2026.csv")


if __name__ == "__main__":
    main()
