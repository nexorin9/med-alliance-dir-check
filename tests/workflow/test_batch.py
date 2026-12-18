"""Task 34：未勾选不出站 / 待人工判定不出站 / 同键重复只一份。"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path: sys.path.insert(0, str(ROOT / "src"))
from alliance_dir.workflow.state import State
from alliance_dir.workflow.submit import SubmitCandidate, select_batch, build_outbound_request, idempotency_key

def _c(cid, checked, manual=False, state=State.PENDING):
    return SubmitCandidate(cid,"H33010600012","name","旧","新","v1",state,checked,manual)

def test_未勾选不出站():
    assert select_batch([_c("a",False)]) == []
    assert len(select_batch([_c("a",True)])) == 1

def test_待人工判定不出站():
    assert select_batch([_c("a",True,manual=True)]) == []

def test_同键重复只一份():
    batch = select_batch([_c("a",True), _c("b",True)])
    assert len(batch) == 1
    assert select_batch([_c("a",True)], existing_keys={idempotency_key("H33010600012","name","旧","新","v1")}) == []

def test_出站请求体带幂等键():
    req = build_outbound_request(_c("a",True))
    assert "Idempotency-Key" in req["headers"]
    assert req["body"]["change_type"] == "name"
