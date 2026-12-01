"""Transactional lease reference implementation; all writers must use same SQLite DB."""
import sqlite3,time
class Lease:
    def __init__(self,path):
        self.path=path
        with sqlite3.connect(path) as c:
            c.execute("CREATE TABLE IF NOT EXISTS lease (resource TEXT PRIMARY KEY, owner TEXT, expiry REAL NOT NULL, token INTEGER NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS output (resource TEXT PRIMARY KEY, value TEXT, token INTEGER)")
    def acquire(self,resource,owner,ttl):
        if not owner or ttl<=0: raise ValueError("owner and positive TTL required")
        with sqlite3.connect(self.path,timeout=10) as c:
            c.execute("BEGIN IMMEDIATE")
            now=time.time()
            r=c.execute("SELECT owner,expiry,token FROM lease WHERE resource=?",(resource,)).fetchone()
            if r and r[1]>now: return None
            token=(r[2] if r else 0)+1
            if r:
                assert c.execute("UPDATE lease SET owner=?,expiry=?,token=? WHERE resource=? AND token=?",(owner,now+ttl,token,resource,r[2])).rowcount==1
            else: c.execute("INSERT INTO lease VALUES(?,?,?,?)",(resource,owner,now+ttl,token))
            return token
    def write(self,resource,owner,token,value):
        with sqlite3.connect(self.path,timeout=10) as c:
            c.execute("BEGIN IMMEDIATE")
            r=c.execute("SELECT owner,expiry,token FROM lease WHERE resource=?",(resource,)).fetchone()
            if not r or r[0]!=owner or r[2]!=token or r[1]<=time.time(): return False
            c.execute("INSERT INTO output VALUES(?,?,?) ON CONFLICT(resource) DO UPDATE SET value=excluded.value,token=excluded.token",(resource,value,token))
            return True
    def release(self,resource,owner,token):
        with sqlite3.connect(self.path,timeout=10) as c:
            return c.execute("UPDATE lease SET expiry=0 WHERE resource=? AND owner=? AND token=? AND expiry>?",(resource,owner,token,time.time())).rowcount==1
