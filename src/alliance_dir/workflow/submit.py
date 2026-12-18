"""幂等键与提交批次筛选（Task 34）。

幂等键 sha256(org_code|field|old|new|dir_version)；只有人工勾选的条目进
提交批次；未勾选项与「待人工判定」条目永不出现在出站请求体；同幂等键重复
提交只产生一份变更单，重投只查回执。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .state import State

__all__ = ["idempotency_key", "SubmitCandidate", "select_batch", "build_outbound_request"]


def idempotency_key(org_code: str, field: str, old: str, new: str, dir_version: str) -> str:
    """幂等键 sha256(org_code|field|old|new|dir_version)。"""
    raw = f"{org_code}|{field}|{old}|{new}|{dir_version}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SubmitCandidate:
    """一条待提交候选（含人工勾选标记与判定元数据）。"""

    item_id: str
    org_code: str
    field: str
    old_value: str
    new_value: str
    dir_version: str
    state: str
    checked: bool
    needs_manual: bool
    object_type: str = "org"
    basis: str = ""
    effective_date: str = ""
    raw_line: int = 0


def select_batch(candidates: list[SubmitCandidate], existing_keys: set[str] | None = None) -> list[SubmitCandidate]:
    """批次筛选：仅取「待确认」且人工勾选且非待人工判定的条目。

    同幂等键已在台账里有回执 → 只查回执不重复提交（从批次中剔除）。
    """
    existing_keys = existing_keys or set()
    selected: list[SubmitCandidate] = []
    seen: set[str] = set()
    for c in candidates:
        if c.state != State.PENDING or not c.checked or c.needs_manual:
            continue
        key = idempotency_key(c.org_code, c.field, c.old_value, c.new_value, c.dir_version)
        if key in existing_keys or key in seen:
            continue
        seen.add(key)
        selected.append(c)
    return selected


def build_outbound_request(c: SubmitCandidate) -> dict:
    """构造出站请求体（字段规范 spec.md §2），带 Idempotency-Key。"""
    return {
        "headers": {
            "Idempotency-Key": idempotency_key(
                c.org_code, c.field, c.old_value, c.new_value, c.dir_version
            ),
        },
        "body": {
            "object_type": c.object_type,
            "change_type": c.field,
            "old_value": c.old_value,
            "new_value": c.new_value,
            "effective_date": c.effective_date,
            "basis": c.basis,
        },
    }
