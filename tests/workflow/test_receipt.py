"""Task 36：回执对账（正常受理 / 驳回回流 / 缺失重查）。"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path: sys.path.insert(0, str(ROOT / "src"))
from alliance_dir.workflow.receipt import Receipt, apply_receipt, reconcile
from alliance_dir.workflow.state import State

def test_正常受理():
    o=apply_receipt(State.SUBMITTED, Receipt("cr1","r1","accepted"))
    assert o.new_state==State.RECEIPTED and o.needs_manual_close

def test_驳回保留原文回流():
    o=apply_receipt(State.SUBMITTED, Receipt("cr2","r2","rejected","平台原文：机构码与登记地冲突"))
    assert o.new_state==State.REJECTED and o.keep_raw
    assert "机构码与登记地冲突" in o.feedback_basis

def test_缺失回执可重查():
    r=reconcile([{"change_request_id":"cr1","receipt_no":"r1"},{"change_request_id":"cr2","receipt_no":""}])
    assert r["pending_receipt"]==1 and r["recheckable"]==["cr2"]
