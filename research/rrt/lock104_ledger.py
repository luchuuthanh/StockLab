import sqlite3,json,hashlib,sys
db=sqlite3.connect("queue.db")
db.execute("CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY,digest TEXT NOT NULL)")
r=json.load(open("request.json"))
assert r["target"]=="research/rrt-lock07-pilot"
assert hashlib.sha256(r["payload"].encode()).hexdigest()==r["sha256"]
with db:
    cur=db.execute("INSERT OR IGNORE INTO requests VALUES (?,?)",(r["id"],r["sha256"]))
    result="accepted" if cur.rowcount else "duplicate"
    assert db.execute("SELECT digest FROM requests WHERE id=?",(r["id"],)).fetchone()[0]==r["sha256"]
assert result==sys.argv[1],result
print("PASS durable ledger",result)
