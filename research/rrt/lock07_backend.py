"""GitHub backend for LOCK05, using injected connector operations.
Candidate commits must contain lease and product atomically; publish via expected head.
No credentials stored. Only isolated test refs permitted.
"""
import json
from lock05_gateway import State
class GitHubBackend:
    def __init__(self,ops,branch):
        if not branch.startswith("research/rrt-lock07-"): raise ValueError("test branch only")
        self.ops,self.branch=ops,branch
    def read(self):
        sha=self.ops.head(self.branch)
        d=json.loads(self.ops.read_file(sha,"research/rrt/LOCK07.json"))
        return State(sha,d["owner"],d["expiry"],d["token"])
    def cas(self,sha,owner,expiry,token,product):
        if self.ops.head(self.branch)!=sha: return None
        files={"research/rrt/LOCK07.json":json.dumps(dict(owner=owner,expiry=expiry,token=token))}
        if product is not None: files["research/rrt/LOCK07-product.txt"]=product
        candidate=self.ops.candidate(sha,files)
        if not self.ops.publish(self.branch,candidate,expected_sha=sha): return None
        return State(candidate,owner,expiry,token)
