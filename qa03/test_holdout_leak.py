import numpy as np, pandas as pd, os, json, sys, hashlib, shutil, glob
sys.path.insert(0, "qa03")
import run_qa03

def make(seed26):
    shutil.rmtree("smoke", ignore_errors=True); os.makedirs("smoke/raw")
    idx = pd.bdate_range("2021-12-02", periods=1243)
    for k, sym in enumerate(["FPT", "GAS", "HPG"]):
        rng = np.random.default_rng(10 + k)                       # phần ≤2025 cố định
        r = rng.normal(0, .015, len(idx)).clip(-.07, .07)
        r26 = np.random.default_rng(seed26 * 100 + k).normal(0, .03, len(idx)).clip(-.07, .07)
        r = np.where(idx.year >= 2026, r26, r)                    # chỉ đổi 2026
        c = 50 * np.exp(np.cumsum(r)); o = np.r_[c[0], c[:-1]]
        hh = np.maximum(o, c) * (1 + np.random.default_rng(1).uniform(0, .01, len(idx)))
        ll = np.minimum(o, c) * (1 - np.random.default_rng(2).uniform(0, .01, len(idx)))
        v = np.random.default_rng(3).integers(200_000, 3_000_000, len(idx))
        pd.DataFrame({"date": idx.strftime("%Y-%m-%d"), "open": o, "high": hh, "low": ll, "close": c, "volume": v}
                     ).to_csv(f"smoke/raw/{sym}.csv", index=False)
    json.dump({"sha256": {}}, open("smoke/manifest.json", "w"))
    run_qa03.OUT, run_qa03.HOLD = "smoke/out", "smoke/holdout"
    run_qa03.main(raw_dir="smoke/raw", manifest="smoke/manifest.json", skip_sha=True)
    return {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
            for p in sorted(glob.glob("smoke/out/*"))}, \
           {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
            for p in sorted(glob.glob("smoke/holdout/*"))}

import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    out1, hold1 = make(1)
    out2, hold2 = make(2)
print("file trong out/:", len(out1), "| out/ giống hệt khi đổi 2026:", out1 == out2)
print("holdout/ thay đổi khi đổi 2026 (phải là True):", hold1 != hold2)
# không có dòng 2026 trong out/
bad = 0
for p in glob.glob("smoke/out/*signals*.csv"):
    d = pd.read_csv(p, index_col=0, parse_dates=True); bad += (d.index.year >= 2026).sum()
for p in glob.glob("smoke/out/*evaluate*.csv"):
    d = pd.read_csv(p); bad += (d["year"] >= 2026).sum()
print("dòng năm 2026 lọt vào out/:", bad)
print(pd.read_csv("smoke/out/FPT_evaluate_2022_2025.csv").head(3).T)
