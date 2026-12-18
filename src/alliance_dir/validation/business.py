"""业务层校验（R5 / R6 / R7 / R9）。

R5 区划段一致（缺 area_code 走拒判）；R6 同区划顺序码唯一（只报冲突、
不编造建议码）；R7 引用完整性（父节点缺失与已停用分列归因，科室不判码结构）；
R9 停用/撤销条目仍作有效项（经验推断，标待确认）。
"""

from __future__ import annotations

from collections import defaultdict

from ..catalog.codes import OrgCodeFormatError, split_org_code
from ..catalog.entities import CatalogEntry, ObjectType, Status
from .area import AreaMismatch, city_segment, compare_area, county_segment
from .rules import RULES, Layer
from .verdicts import Verdict, CONFIDENCE_MEDIUM

__all__ = [
    "AreaVerdictOutcome", "validate_area_consistency", "validate_sequence_unique",
    "validate_referential_integrity", "validate_stopped_entries",
]

#: 顺序码冲突的固定建议动作（不产出任何建议码值）
SEQ_CONFLICT_ACTION = "人工核对并向平台确认"


class AreaVerdictOutcome:
    FAILED = "failed"
    UNDECIDABLE = "undecidable"
    PASSED = "passed"
    COUNTY_HINT = "county_hint"


def validate_area_consistency(entry: CatalogEntry) -> tuple[str, list[Verdict]]:
    """R5：比对机构码内区划段与登记地行政区划。"""
    if entry.object_type is not ObjectType.ORG:
        return AreaVerdictOutcome.PASSED, []
    area_code = (entry.area_code or "").strip()
    if not area_code:
        return AreaVerdictOutcome.UNDECIDABLE, []
    try:
        parts = split_org_code(entry.code)
    except OrgCodeFormatError:
        return AreaVerdictOutcome.UNDECIDABLE, []

    mismatch = compare_area(parts.area_code, area_code)
    if mismatch is None:
        return AreaVerdictOutcome.PASSED, []
    # R5 只比到市级：市级一致、仅县级不同 → 判通过（县级差异另由 area_county_hint 提示）
    if mismatch.level == "县":
        return AreaVerdictOutcome.COUNTY_HINT, []

    verdict = Verdict(
        layer=Layer.BUSINESS, basis=RULES["R5"].basis, raw_line=entry.raw_line,
        object_type=entry.object_type.value, code=entry.code, name=entry.name,
        rule_id="R5",
        suggested_action=(
            f"{mismatch.describe()}；请核对登记地行政区划代码与机构码，"
            f"确认后在区域平台目录变更中提交"
        ),
    )
    return AreaVerdictOutcome.FAILED, [verdict]


def area_county_hint(entry: CatalogEntry) -> str | None:
    """同市级不同县级时的「县级登记差异」提示（R5 通过但需提示）。"""
    if entry.object_type is not ObjectType.ORG or not entry.area_code:
        return None
    try:
        parts = split_org_code(entry.code)
    except OrgCodeFormatError:
        return None
    if city_segment(parts.area_code) == city_segment(entry.area_code) \
            and county_segment(parts.area_code) != county_segment(entry.area_code):
        return (
            f"县级登记差异：机构码县级段「{county_segment(parts.area_code)}」与"
            f"登记地「{county_segment(entry.area_code)}」不同，市级一致，R5 判通过，仅提示"
        )
    return None


def _sequence_key(code: str) -> str | None:
    """机构码的区划 6 位 + 顺序码 5 位 = 唯一键。"""
    try:
        parts = split_org_code(code)
    except OrgCodeFormatError:
        return None
    return parts.area_code + parts.sequence


def validate_sequence_unique(all_entries: list[CatalogEntry]) -> list[Verdict]:
    """R6：按区划 6 位 + 顺序码 5 位分组，计数 > 1 即冲突。

    冲突结论列出同组全部 code/name 与报文行号，建议动作恒为
    :data:`SEQ_CONFLICT_ACTION`，不产出任何建议码值。
    """
    groups: dict[str, list[CatalogEntry]] = defaultdict(list)
    for entry in all_entries:
        if entry.object_type is not ObjectType.ORG:
            continue
        key = _sequence_key(entry.code)
        if key is None:
            continue
        groups[key].append(entry)

    verdicts: list[Verdict] = []
    for members in groups.values():
        if len(members) < 2:
            continue
        codes = "、".join(f"{m.code}（报文第 {m.raw_line} 行）" for m in members)
        names = "、".join(m.name for m in members if m.name)
        detail = (
            f"同市级行政区内顺序码重复：{codes}；涉及名称 {names or '（缺）'}。"
            f"{SEQ_CONFLICT_ACTION}"
        )
        for member in members:
            verdicts.append(Verdict(
                layer=Layer.BUSINESS, basis=RULES["R6"].basis, raw_line=member.raw_line,
                object_type=member.object_type.value, code=member.code, name=member.name,
                rule_id="R6", suggested_action=detail, confidence=CONFIDENCE_MEDIUM,
            ))
    return verdicts


def validate_referential_integrity(
    entry: CatalogEntry,
    known_parents: set[str],
    parent_status: dict[str, str] | None = None,
) -> list[Verdict]:
    """R7：科室挂机构 / 人员挂机构（可再挂科室）的引用完整性。

    科室不做码结构判定（资产层未覆盖科室码位义）；只判父节点是否存在、
    是否已停用，两者分列归因。
    """
    if entry.object_type is ObjectType.ORG:
        return []
    parent = (entry.parent_code or "").strip()
    if not parent:
        return [Verdict(
            layer=Layer.BUSINESS, basis=RULES["R7"].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code=entry.code, name=entry.name,
            rule_id="R7", suggested_action="缺父级机构/科室代码（parent_code），请补齐引用后重新提交",
        )]
    if parent not in known_parents:
        return [Verdict(
            layer=Layer.BUSINESS, basis=RULES["R7"].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code=entry.code, name=entry.name,
            rule_id="R7", suggested_action=f"父节点「{parent}」不存在（父节点缺失），请核对所属机构/科室代码",
        )]
    status = (parent_status or {}).get(parent, "active")
    if status != "active":
        return [Verdict(
            layer=Layer.BUSINESS, basis=RULES["R7"].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code=entry.code, name=entry.name,
            rule_id="R7",
            suggested_action=f"父节点「{parent}」已停用（父节点已停用），请改挂有效机构/科室或先启用父节点",
        )]
    return []


def validate_stopped_entries(entry: CatalogEntry, platform_active: bool | None = None) -> list[Verdict]:
    """R9（经验推断）：已停用/撤销条目仍作为有效待整改项 → 标待确认。"""
    if platform_active is None:
        return []
    if entry.status in (Status.INACTIVE, Status.REVOKED) and platform_active:
        return [Verdict(
            layer=Layer.BUSINESS, basis=RULES["R9"].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code=entry.code, name=entry.name,
            rule_id="R9", confidence=CONFIDENCE_MEDIUM, needs_manual=True,
            suggested_action="本院已停用/撤销但平台仍标有效（经验推断，无外部条款依据），请人工确认是否提交停用变更",
        )]
    return []
