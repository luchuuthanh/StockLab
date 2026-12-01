import sqlite3, hashlib, time
class Gateway:
 def __init__(self,path):
  self.db=sqlite3.connect(path,timeout=10,isolation_level=None)
  self.db.executescript("CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY, owner TEXT, expiry REAL, token INTEGER, sha TEXT); INSERT OR IGNORE INTO state VALUES(1,'',0,0,'base'); CREATE TABLE IF NOT EXISTS ledger(id TEXT PRIMARY KEY,digest TEXT,product BLOB,token INTEGER,sha TEXT);")
 def acquire(self,owner,ttl,now):
  assert owner and 0<ttl<=600
  self.db.execute("BEGIN IMMEDIATE")
  try:
   o,e,t,s=self.db.execute("SELECT owner,expiry,token,sha FROM state").fetchone()
   if e>now: raise ValueError("busy")
   self.db.execute("UPDATE state SET owner=?,expiry=?,token=? WHERE id=1",(owner,now+ttl,t+1))
   self.db.commit();return t+1,s
  except: self.db.rollback();raise
 def publish(self,owner,token,sha,request,product,source,verified,now):
  digest=hashlib.sha256(product).hexdigest()
  if verified.get(source)!=digest: raise ValueError("source")
  self.db.execute("BEGIN IMMEDIATE")
  try:
   o,e,t,s=self.db.execute("SELECT owner,expiry,token,sha FROM state").fetchone()
   if (o,t,s)!=(owner,token,sha) or e<=now: raise ValueError("lease/CAS")
   if self.db.execute("SELECT 1 FROM ledger WHERE id=? OR digest=?",(request,digest)).fetchone(): raise ValueError("duplicate")
   new=hashlib.sha256((sha+request+digest).encode()).hexdigest()
   self.db.execute("INSERT INTO ledger VALUES(?,?,?,?,?)",(request,digest,product,token,new))
   self.db.execute("UPDATE state SET sha=? WHERE id=1",(new,))
   self.db.commit();return new
  except: self.db.rollback();raise
