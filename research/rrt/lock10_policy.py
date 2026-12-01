"""Non-secret policy preflight; not a substitute for GitHub enforcement."""
TRUSTED="refs/heads/research/rrt-gateway-trusted"
def eligible(ref,event,environment,protected,repo_secret_removed):
    return (ref==TRUSTED and event=="push" and environment=="RRT-GATEWAY"
            and protected and repo_secret_removed)
if __name__=="__main__":
    good=(TRUSTED,"push","RRT-GATEWAY",True,True)
    assert eligible(*good)
    for i,v in enumerate(["refs/heads/research/worker","pull_request_target","other",False,False]):
        args=list(good);args[i]=v;assert not eligible(*args)
    print("PASS policy model 6 cases; no live isolation asserted")
