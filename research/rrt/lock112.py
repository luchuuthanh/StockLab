import subprocess,json,base64,hashlib,concurrent.futures
R="luchuuthanh/StockLab"; B="research/rrt-lock112"
def api(*args): return json.loads(subprocess.check_output(["gh","api",*args]))
def head(): return api("repos/"+R+"/branches/"+B)["commit"]["sha"]
def publish(s,files):
 q="mutation($i:CreateCommitOnBranchInput!){createCommitOnBranch(input:$i){commit{oid}}}"
 i=dict(branch=dict(repositoryNameWithOwner=R,branchName=B),expectedHeadOid=s,message=dict(headline="LOCK112 synthetic atomic product"),fileChanges=dict(additions=[dict(path=k,contents=base64.b64encode(v.encode()).decode()) for k,v in files.items()]))
 p=subprocess.run(["gh","api","graphql","--input","-"],input=json.dumps(dict(query=q,variables=dict(i=i))),text=True,capture_output=True)
 return json.loads(p.stdout)["data"]["createCommitOnBranch"]["commit"]["oid"] if p.returncode==0 else None
r=api("repos/"+R+"/actions/runs/46574033047")
assert r["head_branch"]=="research/rrt-lock10-worker" and r["head_sha"]=="8f3a70d274b850ef2050491443d087316105b79f" and r["conclusion"]=="success"
a=api("repos/"+R+"/actions/artifacts/15451926724")
assert a["workflow_run"]["id"]==r["id"] and a["name"]=="synthetic-queue"
print("PASS source metadata (not artifact bytes)")
s=head(); product="synthetic LOCK112"; ledger=json.dumps(dict(id="LOCK112-001",digest=hashlib.sha256(product.encode()).hexdigest(),source=r["id"]))
files={"research/rrt/lock112-product.txt":product,"research/rrt/lock112-ledger.json":ledger}
with concurrent.futures.ThreadPoolExecutor(2) as e: results=list(e.map(lambda _:publish(s,files),range(2)))
assert sum(x is not None for x in results)==1,results
h=head(); assert h in results
c=api("repos/"+R+"/commits/"+h)
assert set(files)<=set(f["filename"] for f in c["files"])
assert publish(s,files) is None
print("PASS atomic commit and concurrent CAS",h)
