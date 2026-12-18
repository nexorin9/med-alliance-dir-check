"""Task 35：提交客户端（正常受理 / 退避成功 / 401 不重试 / 全失败留待确认）。"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path: sys.path.insert(0, str(ROOT / "src"))
from alliance_dir.workflow.change_client import ChangeClient
from alliance_dir.workflow.state import State

class Resp:
    def __init__(self,code,payload=None): self.status_code=code; self._p=payload or {}
    def json(self): return self._p
class Client:
    def __init__(self,items): self.items=list(items); self.calls=0
    def post(self,*a,**k):
        self.calls+=1
        x=self.items.pop(0)
        if isinstance(x,Exception): raise x
        return x
REQ={"headers":{"Idempotency-Key":"k"},"body":{"object_type":"org"}}

def test_正常受理():
    c=Client([Resp(200,{"change_request_id":"cr1","receipt_no":"r1","state":"submitted"})])
    o=ChangeClient("https://api.example.com","t",c).submit(REQ)
    assert o.accepted and o.state==State.SUBMITTED and o.receipt_no=="r1"

def test_退避后成功():
    c=Client([Resp(500),Resp(503),Resp(200,{"change_request_id":"cr2","receipt_no":"r2"})])
    o=ChangeClient("https://api.example.com","t",c).submit(REQ)
    assert o.accepted and o.retries==2 and c.calls==3

def test_401不重试():
    c=Client([Resp(401)])
    o=ChangeClient("https://api.example.com","t",c).submit(REQ)
    assert not o.accepted and o.error_code=="INVALID_CREDENTIAL" and c.calls==1

def test_全失败留待确认():
    c=Client([TimeoutError(),TimeoutError(),TimeoutError()])
    o=ChangeClient("https://api.example.com","t",c).submit(REQ)
    assert not o.accepted and o.state==State.PENDING and o.retries==3
