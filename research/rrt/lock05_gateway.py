"""Cooperative gateway. Backend must atomically CAS lease and product together."""
from dataclasses import dataclass
import time
@dataclass(frozen=True)
class State:
    sha:str
    owner:str
    expiry:float
    token:int
class Gateway:
    def __init__(self,backend,clock=time.time):
        self.backend=backend
        self.clock=clock
    def acquire(self,owner,ttl):
        if not owner or ttl<=0: raise ValueError("invalid lease")
        s=self.backend.read()
        now=self.clock()
        if s.expiry>now: return None
        return self.backend.cas(s.sha,owner,now+ttl,s.token+1,None)
    def write(self,owner,token,expected_sha,product):
        s=self.backend.read()
        if (s.sha!=expected_sha or s.owner!=owner or s.token!=token or s.expiry<=self.clock()):
            return None
        return self.backend.cas(s.sha,owner,s.expiry,token,product)
    def release(self,owner,token,expected_sha):
        s=self.backend.read()
        if s.sha!=expected_sha or s.owner!=owner or s.token!=token or s.expiry<=self.clock(): return None
        return self.backend.cas(s.sha,owner,0,token,None)
