"""结构层校验（R1 / R2 / R3 / F1）。

结构层只管「这条码本身长得对不对、必填字段齐不齐」——
科室码位义在官方资产层未覆盖，因此科室**不做码结构判定**。
S / E 码的机构类别码段（第 8–9 位）落在外置类别码字典内；字典不可用
时标「类别码未校验」降级，不把查不到判成非法码。
"""

from __future__ import annotations

from ..catalog.codes import (
    CodeFormatError,
    OrgCodeFormatError,
    category_segment,
    describe_org_code_error,
    describe_practitioner_error,
)
from ..catalog.entities import CatalogEntry, ObjectType
from .rules import RULES, Layer
from .verdicts import Verdict, CONFIDENCE_MEDIUM

__all__ = [
    "validate_entry_structure",
    "STRUCTURE_UNVERIFIED",
    "validate_category_code",
]

#: 类别码字典不可用时的降级标记
STRUCTURE_UNVERIFIED = "类别码未校验"


def validate_entry_structure(entry: CatalogEntry) -> list[Verdict]:
    """对一条目录条目做结构层判定，返回命中的判定列表（可能为空）。"""
    # F1 必填字段：所有类型都要有码与名称
    if not (entry.code or "").strip():
        return [Verdict(
            layer=Layer.STRUCTURE, basis=RULES["F1"].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code="", name=entry.name, rule_id="F1",
            suggested_action=f"该{_type_zh(entry.object_type)}行没有编码，请补齐后再重新提交本条目录",
        )]
    if not (entry.name or "").strip():
        return [Verdict(
            layer=Layer.STRUCTURE, basis=RULES["F1"].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code=entry.code, name="", rule_id="F1",
            suggested_action=f"该{_type_zh(entry.object_type)}行没有名称，请补齐名称后再重新提交本条目录",
        )]

    if entry.object_type is ObjectType.DEPT:
        # 科室码位义未在资产层覆盖，跳过码结构判定（结论注明「资产未覆盖」）
        return []

    if entry.object_type is ObjectType.ORG:
        error = describe_org_code_error(entry.code)
        if error is not None:
            return [Verdict(
                layer=Layer.STRUCTURE, basis=RULES["R1"].basis, raw_line=entry.raw_line,
                object_type=entry.object_type.value, code=entry.code, name=entry.name,
                rule_id="R1",
                suggested_action=(
                    f"机构码第 {error.position} 位应为{error.expected}，实际为「{error.actual}」"
                    f"（{error}）；请核对源系统机构码后回写"
                ),
            )]
        return []

    # 人员 / 系统码（R2 / R3）
    error: CodeFormatError | None = describe_practitioner_error(entry.code)
    if error is not None:
        rule_id = "R3" if entry.code[:1] in ("S", "E") else "R2"
        return [Verdict(
            layer=Layer.STRUCTURE, basis=RULES[rule_id].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code=entry.code, name=entry.name,
            rule_id=rule_id,
            suggested_action=(
                f"码第 {error.position} 位应为{error.expected}，实际为「{error.actual}」"
                f"（{error}）；请核对源系统编码后回写"
            ),
        )]
    return []


def validate_category_code(
    entry: CatalogEntry, category_dict: set[str] | None = None,
) -> Verdict | None:
    """S / E 码第 8–9 位类别码段校验。

    * 类别码字典齐备且越界 → 结构层判定「类别码非法」；
    * 类别码字典不可用（``None``）→ 标「类别码未校验」降级（不判非法），
      置信度降为中，并计入未校验条数（由调用方汇总）。
    """
    segment = category_segment(entry.code)
    if segment is None:
        return None
    if category_dict is None:
        return Verdict(
            layer=Layer.STRUCTURE, basis=RULES["R3"].basis + f"（{STRUCTURE_UNVERIFIED}）",
            raw_line=entry.raw_line, object_type=entry.object_type.value,
            code=entry.code, name=entry.name, rule_id="R3",
            confidence=CONFIDENCE_MEDIUM, unverified=True, needs_manual=False,
            suggested_action=f"类别码段「{segment}」未校验（外置类别码字典不可用），暂不判非法，请待字典恢复后复核",
        )
    if segment not in category_dict:
        return Verdict(
            layer=Layer.STRUCTURE, basis=RULES["R3"].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code=entry.code, name=entry.name,
            rule_id="R3",
            suggested_action=f"机构类别码段「{segment}」不在外置类别码字典内，请核对编码第 8–9 位",
        )
    return None


def _type_zh(object_type: ObjectType) -> str:
    return {
        ObjectType.ORG: "机构",
        ObjectType.DEPT: "科室",
        ObjectType.PRACTITIONER: "人员",
    }.get(object_type, "目录")
