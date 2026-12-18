"""角色边界硬隔离（Task 37）：可提交 / 只提议。

总院对接岗可提交，成员单位账号只读+提议；提交动作按账号角色硬隔离
（本地台账层校验，不靠界面藏按钮），越权提交在本地即被拒并记审计；
只读账号可把差异项标为已忽略并附提议说明，不产生任何变更单。
"""

from __future__ import annotations

from dataclasses import dataclass

from .state import State

__all__ = ["Role", "ILLEGAL_ROLE", "can_submit", "can_propose", "RoleGuard", "AuditEvent"]

ILLEGAL_ROLE = "ILLEGAL_ROLE"

#: 角色
ROLE_SUBMITTER = "总院对接岗"
ROLE_PROPOSER = "成员单位信息员"
ROLE_REVIEWER = "医务科会签"


class Role:
    SUBMITTER = ROLE_SUBMITTER
    PROPOSER = ROLE_PROPOSER
    REVIEWER = ROLE_REVIEWER


def can_submit(role: str) -> bool:
    return role in (Role.SUBMITTER,)


def can_propose(role: str) -> bool:
    return role in (Role.SUBMITTER, Role.PROPOSER, Role.REVIEWER)


@dataclass(frozen=True)
class AuditEvent:
    role: str
    action: str
    allowed: bool
    code: str = ""


@dataclass
class RoleGuard:
    """台账层角色守卫（与 ledger 共用审计链）。"""

    role: str
    audit: list[AuditEvent] | None = None

    def __post_init__(self) -> None:
        if self.audit is None:
            self.audit = []

    def guard_submit(self) -> bool:
        allowed = can_submit(self.role)
        self.audit.append(AuditEvent(self.role, "submit", allowed, "" if allowed else ILLEGAL_ROLE))
        return allowed

    def propose_ignore(self, reason: str) -> tuple[str, bool]:
        """只读账号的「提议」动作：标已忽略+提议说明，不产生变更单。"""
        allowed = can_propose(self.role) and bool(reason.strip())
        self.audit.append(AuditEvent(self.role, "propose_ignore", allowed, "" if allowed else ILLEGAL_ROLE))
        return (State.IGNORED, False) if allowed else (State.PENDING, False)
