import hashlib,json,sys
from pathlib import Path
def verify():
    man=json.loads(Path("qa03/manifest.json").read_text())
    paths={}
    for sym,h in man["sha256"].items():
        matches=list(Path("qa03/data_raw").rglob(sym+".csv"))
        if len(matches)!=1: sys.exit(f"{sym}: expected exactly one CSV, got {len(matches)}")
        p=matches[0]
        got=hashlib.sha256(p.read_bytes()).hexdigest()
        print(sym,got,flush=True)
        if got!=h: sys.exit(f"{sym}: SHA-256 mismatch")
        paths[sym]=p
    print("SHA-256 verified for all three original files")
    return paths
if __name__=="__main__":
    verify()
