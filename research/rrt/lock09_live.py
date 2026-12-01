import os,json,subprocess,time,concurrent.futures
R="luchuuthanh/StockLab"
B="research/rrt-lock07-pilot"
P="research/rrt/LOCK07.json"
def api(query,variables):
    p=subprocess.run(["gh","api","graphql","--input","-"],input=json.dumps(dict(query=query,variables=variables)),text=True,capture_output=True)
    if p.returncode: return None
    return json.loads(p.stdout).get("data")
def read():
    d=api('query($r:String!){repository(owner:"luchuuthanh",name:"StockLab"){ref(qualifiedName:$r){target{oid ... on Commit{file:tree{oid}}}}}}',{"r":"refs/heads/"+B})
    sha=d["repository"]["ref"]["target"]["oid"]
    raw=subprocess.check_output(["gh","api",f"repos/{R}/contents/{P}?ref={sha}","--jq",".content"],text=True)
    import base64
    return sha,json.loads(base64.b64decode(raw))
def cas(sha,state,product=None):
    import base64
    files={P:json.dumps(state)}
    if product is not None: files["research/rrt/LOCK09-product.txt"]=product
    additions=[dict(path=p,contents=base64.b64encode(v.encode()).decode()) for p,v in files.items()]
    d=api("mutation($i:CreateCommitOnBranchInput!){createCommitOnBranch(input:$i){commit{oid}}}",{"i":{"branch":{"repositoryNameWithOwner":R,"branchName":B},"expectedHeadOid":sha,"message":{"headline":"LOCK09 isolated gateway CAS"},"fileChanges":{"additions":additions}}})
    return d["createCommitOnBranch"]["commit"]["oid"] if d and d.get("createCommitOnBranch") else None
sha,s=read()
assert s["expiry"]<=time.time()
with concurrent.futures.ThreadPoolExecutor(2) as e:
    results=list(e.map(lambda o:cas(sha,dict(owner=o,token=s["token"]+1,expiry=time.time()+30)),["A","B"]))
assert sum(bool(x) for x in results)==1,results
h,a=read(); assert h in results and a["expiry"]>time.time()
print("PASS real CAS race",results,flush=True)
def write(owner,token,expected,product):
    h,s=read()
    if h!=expected or s["owner"]!=owner or s["token"]!=token or s["expiry"]<=time.time(): return None
    return cas(h,s,product)
assert not write("intruder",a["token"],h,"bad")
assert not write(a["owner"],0,h,"bad")
assert not write(a["owner"],a["token"],sha,"bad")
w=write(a["owner"],a["token"],h,"valid");assert w
print("PASS owner token SHA and valid write",w,flush=True)
while time.time()<=a["expiry"]: time.sleep(1)
assert not write(a["owner"],a["token"],w,"expired")
c=cas(w,dict(owner="C",token=a["token"]+1,expiry=time.time()+120));assert c
assert not write(a["owner"],a["token"],c,"stale")
assert not cas(w,a,"stale CAS")
assert write("C",a["token"]+1,c,"recovered")
print("PASS expiry takeover stale fencing",flush=True)
print(subprocess.check_output(["gh","api",f"repos/{R}/commits/{c}","--jq","{author:.author.login,committer:.committer.login,sha:.sha}"],text=True))
