"""Task 37：角色边界（可提交放行 / 只读拒绝 / 提议不产生变更单）。"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path: sys.path.insert(0, str(ROOT / "src"))
from alliance_dir.workflow.roles import Role, RoleGuard, can_submit, ILLEGAL_ROLE
from alliance_dir.workflow.state import State

def test_可提交放行():
    assert can_submit(Role.SUBMITTER)
    g=RoleGuard(Role.SUBMITTER)
    assert g.guard_submit()

def test_只读角色拒绝并记审计():
    assert not can_submit(Role.PROPOSER)
    g=RoleGuard(Role.PROPOSER)
    assert not g.guard_submit()
    assert g.audit[-1].code==ILLEGAL_ROLE

def test_提议不产生变更单():
    g=RoleGuard(Role.PROPOSER)
    state,has_change=g.propose_ignore("成员单位无提交权限，建议总院核对")
    assert state==State.IGNORED and has_change is False
