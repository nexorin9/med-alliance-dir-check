"""Task 32：状态机合法链路 / 非法迁移 / 已忽略缺原因。"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path: sys.path.insert(0, str(ROOT / "src"))
import pytest
from alliance_dir.workflow.state import (State, can_transition, transition,
                                         TransitionError, ILLEGAL_TRANSITION, MISSING_REASON)

def test_合法链路():
    for a,b in [(State.PENDING,State.SUBMITTED),(State.SUBMITTED,State.RECEIPTED),
                (State.RECEIPTED,State.CLOSED),(State.SUBMITTED,State.REJECTED),
                (State.REJECTED,State.PENDING)]:
        assert can_transition(a,b)
        assert transition(a,b).allowed

def test_非法迁移被拒():
    with pytest.raises(TransitionError) as e:
        transition(State.PENDING, State.CLOSED)
    assert e.value.code == ILLEGAL_TRANSITION

def test_已忽略缺原因被拒():
    with pytest.raises(TransitionError) as e:
        transition(State.PENDING, State.IGNORED, "")
    assert e.value.code == MISSING_REASON
    assert transition(State.PENDING, State.IGNORED, "成员单位无提交权限").allowed

def test_闭环不可回退():
    assert not can_transition(State.CLOSED, State.PENDING)
