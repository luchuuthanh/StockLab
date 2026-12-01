import subprocess,json,base64,hashlib,time,io,zipfile
R="luchuuthanh/StockLab"; B="research/rrt-lock112"
def api(*a): return json.loads(subprocess.check_output(["gh","api",*a]))
def head(): return api("repos/"+R+"/branches/"+B)["commit"]["sha"]
def read(path,s): return base64.b64decode(api("repos/"+R+"/contents/"+path+"?ref="+s)["content"])
def publish(s,files):
 q="mutation($i:CreateCommitOnBranchInput!){createCommitOnBranch(input:$i){commit{oid}}}"
 i=dict(branch=dict(repositoryNameWithOwner=R,branchName=B),expectedHeadOid=s,message=dict(headline="LOCK113 synthetic transaction"),fileChanges=dict(additions=[dict(path=k,contents=base64.b64encode(v).decode()) for k,v in files.items()]))
 p=subprocess.run(["gh","api","graphql","--input","-"],input=json.dumps(dict(query=q,variables=dict(i=i))),text=True,capture_output=True)
 return json.loads(p.stdout)["data"]["createCommitOnBranch"]["commit"]["oid"] if p.returncode==0 else None
r=api("repos/"+R+"/actions/runs/46574033047"); a=api("repos/"+R+"/actions/artifacts/15451926724")
assert r["head_sha"]=="8f3a70d274b850ef2050491443d087316105b79f" and r["conclusion"]=="success" and a["workflow_run"]["id"]==r["id"] and a["name"]=="synthetic-queue"
z=subprocess.check_output(["gh","api","repos/"+R+"/actions/artifacts/15451926724/zip"])
with zipfile.ZipFile(io.BytesIO(z)) as f: req=json.loads(f.read("request.json"))
data=req["payload"].encode(); assert hashlib.sha256(data).hexdigest()==req["sha256"] and req["target"]=="research/rrt-lock07-pilot"
print("PASS actual artifact payload digest")
prefix="research/rrt/lock113-"; s=head()
lease=dict(owner="A",token=1,expiry=time.time()+120)
s=publish(s,{prefix+"lease.json":json.dumps(lease).encode(),prefix+"ledger.json":b"{}"}); assert s
def submit(owner,token,expected):
 if head()!=expected: return "stale"
 l=json.loads(read(prefix+"lease.json",expected)); ledger=json.loads(read(prefix+"ledger.json",expected))
 if l["owner"]!=owner or l["token"]!=token or l["expiry"]<=time.time(): return "lease"
 if req["id"] in ledger: return "duplicate"
 ledger[req["id"]]=req["sha256"]
 return publish(expected,{prefix+"ledger.json":json.dumps(ledger).encode(),prefix+"product.txt":data,prefix+"lease.json":json.dumps(l).encode()})
assert submit("B",1,s)=="lease" and submit("A",0,s)=="lease"
h=submit("A",1,s); assert h and len(h)==40
assert submit("A",1,s)=="stale"
assert submit("A",1,head())=="duplicate"
assert read(prefix+"product.txt",h)==data
print("PASS owner fencing CAS and duplicate with fresh SHA",h)
l=dict(owner="A",token=1,expiry=time.time()-1)
h2=publish(head(),{prefix+"lease.json":json.dumps(l).encode()}); assert h2
assert submit("A",1,h2)=="lease"
print("PASS expired lease; TTL checked client-side")
