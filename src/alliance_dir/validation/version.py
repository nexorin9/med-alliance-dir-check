"""版本对齐层（R8）：版本差 vs 值不一致（Task 16）。

两侧目录版本或生效日期不可比时，差异单列「版本差」子类而不是「值不一致」；
平台版本语义未公开 → 该子类一律标「待人工判定」并禁止进入自动提交批次；
版本可比时才走值比对结论。
"""

from __future__ import annotations

from dataclasses import dataclass

from ..catalog.entities import CatalogEntry
from .rules import RULES, Layer
from .verdicts import Verdict, CONFIDENCE_LOW, STATUS_PENDING_MANUAL

__all__ = ["VersionOutcome", "check_version_comparable", "version_gap_verdict", "VALUE_DIFF_ACTION"]

VALUE_DIFF_ACTION = "版本可比，按值不一致结论提交变更"


class VersionOutcome:
    COMPARABLE = "comparable"
    GAP = "version_gap"


@dataclass(frozen=True)
class VersionCheck:
    comparable: bool
    reason: str


def check_version_comparable(local: CatalogEntry, region: CatalogEntry | None) -> VersionCheck:
    """版本可比性判定：两侧 version / effective_date 齐备且语义可比。

    缺任一侧生效日期、或两侧版本字符串语义无法比较（平台语义未公开），
    一律判不可比 → 版本差 → 待人工判定。
    """
    if region is None:
        return VersionCheck(False, "区域侧无对应条目，无法做版本比对")
    if not (local.version or "").strip() or not (region.version or "").strip():
        return VersionCheck(False, "一侧缺 version，版本语义不可比")
    if not (local.effective_date or "").strip() or not (region.effective_date or "").strip():
        return VersionCheck(False, "一侧缺 effective_date，版本语义不可比")
    # 版本字符串前缀不同（如 v2026.11 与 20261122）视为语义不可比
    local_prefixed = local.version.startswith("v")
    region_prefixed = region.version.startswith("v")
    if local_prefixed != region_prefixed:
        return VersionCheck(False, "两侧版本命名语义不同，平台版本语义未公开，不可比")
    return VersionCheck(True, "")


def version_gap_verdict(entry: CatalogEntry, reason: str) -> Verdict:
    """产出「版本差」子类判定，标待人工判定。"""
    return Verdict(
        layer=Layer.VERSION, basis=RULES["R8"].basis, raw_line=entry.raw_line,
        object_type=entry.object_type.value, code=entry.code, name=entry.name,
        rule_id="R8", confidence=CONFIDENCE_LOW, status=STATUS_PENDING_MANUAL,
        needs_manual=True, version_gap=True,
        suggested_action=f"版本差（{reason}）：平台版本语义未公开，待人工判定，不进入自动提交批次",
    )
