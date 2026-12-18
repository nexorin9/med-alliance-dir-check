"""差异项 6 态状态机（Task 32）：合法迁移 + 非法迁移拒绝 + 审计。

待确认 → 已提交 → 已回执 → 已闭环；已提交/已回执 → 驳回待重提 → 待确认；
任意 → 已忽略（须带原因）。非法迁移直接拒绝并写审计，不静默改状态、
不替人推进业务状态。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "State", "ALLOWED", "ILLEGAL_TRANSITION", "MISSING_REASON",
    "TransitionError", "can_transition", "transition", "AuditEntry",
]

ILLEGAL_TRANSITION = "ILLEGAL_TRANSITION"
MISSING_REASON = "MISSING_REASON"


class State:
    PENDING = "待确认"
    SUBMITTED = "已提交"
    RECEIPTED = "已回执"
    CLOSED = "已闭环"
    REJECTED = "驳回待重提"
    IGNORED = "已忽略"


#: 允许迁移白名单（源状态 → 目标状态集合）
ALLOWED: dict[str, set[str]] = {
    State.PENDING: {State.SUBMITTED, State.IGNORED},
    State.SUBMITTED: {State.RECEIPTED, State.REJECTED, State.IGNORED},
    State.RECEIPTED: {State.CLOSED, State.REJECTED, State.IGNORED},
    State.REJECTED: {State.PENDING, State.IGNORED},
    State.CLOSED: {State.IGNORED},
    State.IGNORED: set(),
}

IGNORE_STATE = State.IGNORED


@dataclass(frozen=True)
class AuditEntry:
    """状态迁移审计条目。"""

    item_id: str
    from_state: str
    to_state: str
    reason: str
    allowed: bool
    error_code: str = ""


class TransitionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def can_transition(current: str, target: str) -> bool:
    return target in ALLOWED.get(current, set())


def transition(current: str, target: str, reason: str = "") -> AuditEntry:
    """执行迁移校验，返回审计条目；非法则抛 :class:`TransitionError`。"""
    if target == IGNORE_STATE and not reason.strip():
        entry = AuditEntry("", current, target, reason, False, MISSING_REASON)
        raise TransitionError(MISSING_REASON, "「已忽略」必须带原因")
    if not can_transition(current, target):
        entry = AuditEntry("", current, target, reason, False, ILLEGAL_TRANSITION)
        raise TransitionError(ILLEGAL_TRANSITION, f"非法迁移：{current} → {target}")
    return AuditEntry("", current, target, reason, True)
