"""回执对账与驳回原文留存（Task 36）。

回执 {change_request_id, receipt_no, state} 推进差异项状态（已提交→已回执）；
驳回时保留回执原文并回流归因（原文进下一步归因输入）；「已回执」到
「已闭环」需要人工确认；缺失回执的记录标「待回执」并可重查。
"""

from __future__ import annotations

from dataclasses import dataclass

from .state import State

__all__ = ["Receipt", "ReceiptOutcome", "apply_receipt", "reconcile"]

PENDING_RECEIPT = "待回执"


@dataclass(frozen=True)
class Receipt:
    change_request_id: str
    receipt_no: str
    state: str
    raw_text: str = ""


@dataclass(frozen=True)
class ReceiptOutcome:
    new_state: str
    keep_raw: bool
    needs_manual_close: bool
    feedback_basis: str = ""


def apply_receipt(current: str, receipt: Receipt | None) -> ReceiptOutcome:
    """按回执推进状态；驳回保留原文并回流归因。"""
    if receipt is None:
        return ReceiptOutcome(PENDING_RECEIPT, False, False)
    state = receipt.state.lower()
    if state in ("accepted", "受理", "已受理"):
        return ReceiptOutcome(State.RECEIPTED, False, True)  # 闭环需人工确认
    if state in ("rejected", "驳回", "已驳回"):
        return ReceiptOutcome(
            State.REJECTED, True, False,
            feedback_basis=receipt.raw_text or f"平台驳回（回执号 {receipt.receipt_no}）",
        )
    return ReceiptOutcome(PENDING_RECEIPT, False, False)


def reconcile(records: list[dict]) -> dict:
    """对账：提交记录与回执一一对应，缺回执标「待回执」可重查。"""
    missing = [r for r in records if not r.get("receipt_no")]
    return {
        "total": len(records),
        "with_receipt": len(records) - len(missing),
        "pending_receipt": len(missing),
        "recheckable": [r.get("change_request_id") for r in missing],
    }
