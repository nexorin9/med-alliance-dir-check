"""判定内核统一入口（Task 5）：三层校验 + 归因折叠 + 歧义拒绝。

把一条目录条目（dict 或 :class:`CatalogEntry`）与判定上下文（外置字典、
父节点、同批条目）跑过结构层 → 字典层 → 业务层，折叠为一条主归因。
这是「判得对」的核心，判定顺序固定、可重放、可在金标准上跑混淆矩阵。
"""

from __future__ import annotations

from dataclasses import dataclass

from ..catalog.codes import OrgCodeFormatError, split_org_code
from ..catalog.diff import Ambiguity, find_ambiguities
from ..catalog.entities import CatalogEntry, ObjectType, Status
from .attribution import FoldedAttribution, fold_attribution, unjudgeable_verdict
from .area import compare_area
from .business import (
    area_county_hint,
    validate_area_consistency,
    validate_referential_integrity,
    validate_sequence_unique,
)
from .dictionary import DictionaryStore
from .rules import RULES, Layer
from .structure import validate_category_code, validate_entry_structure
from .verdicts import (
    Verdict, CONFIDENCE_LOW, STATUS_PENDING, STATUS_PENDING_MANUAL,
)

__all__ = ["JudgeContext", "judge_entry", "judge_batch", "entry_from_dict", "predicted_layer"]


@dataclass
class JudgeContext:
    """判定上下文（外置依赖都注入，便于测试与降级）。"""

    dictionary: DictionaryStore | None = None
    known_parents: set[str] | None = None
    parent_status: dict[str, str] | None = None
    category_dict: set[str] | None = None
    all_entries: list[CatalogEntry] | None = None
    dictionary_available: bool = True
    model_available: bool = True


def entry_from_dict(raw: dict) -> CatalogEntry:
    """把 case 的 input.entry（dict）转成 CatalogEntry。"""
    return CatalogEntry(
        object_type=ObjectType(raw["object_type"]),
        code=str(raw.get("code", "") or ""),
        name=str(raw.get("name", "") or ""),
        parent_code=(str(raw["parent_code"]) if raw.get("parent_code") else None),
        status=Status(raw.get("status", "active")),
        org_level=(str(raw["org_level"]) if raw.get("org_level") else None),
        area_code=(str(raw["area_code"]) if raw.get("area_code") else None),
        version=str(raw.get("version", "") or ""),
        effective_date=str(raw.get("effective_date", "") or ""),
        raw_line=int(raw.get("raw_line", 0) or 0),
    )


def judge_entry(entry: CatalogEntry, ctx: JudgeContext) -> list[Verdict]:
    """对一条条目跑三层校验，返回**折叠后**的判定列表（0 或 1 条主归因）。

    判定顺序固定：结构层 → 字典层 → 业务层。任一层命中先把该层判定收集，
    最终由 :func:`fold_attribution` 按优先级选主归因、保留次要依据。
    歧义与版本差作为特殊判定单列。
    """
    raw_verdicts: list[Verdict] = []

    # 1. 结构层
    raw_verdicts.extend(validate_entry_structure(entry))
    # 类别码段（S/E 码）：字典不可用 → 降级为「未校验」
    cat_dict = ctx.category_dict if ctx.dictionary_available else None
    cat_verdict = validate_category_code(entry, cat_dict)
    if cat_verdict is not None:
        raw_verdicts.append(cat_verdict)

    structure_ok = not any(v.layer == Layer.STRUCTURE and not v.unverified for v in raw_verdicts)

    # 2. 字典层（仅机构码；字典表为 medical-institution）
    dict_status: str | None = None
    if entry.object_type is ObjectType.ORG and structure_ok:
        if ctx.dictionary is not None:
            dict_status = ctx.dictionary.lookup(entry.code)
        elif ctx.dictionary_available:
            # 无字典表但标可用：视为未校验，不误判非法
            dict_status = "字典层未校验"
        else:
            dict_status = "字典层未校验"
        if dict_status == "字典层缺失":
            raw_verdicts.append(Verdict(
                layer=Layer.DICTIONARY, basis=RULES["R4"].basis, raw_line=entry.raw_line,
                object_type=entry.object_type.value, code=entry.code, name=entry.name,
                rule_id="R4",
                suggested_action=f"机构码「{entry.code}」不在官方编码字典中（字典版本 {ctx.dictionary.version if ctx.dictionary else '未知'}），请核对码值",
            ))
        elif dict_status == "字典层未校验":
            raw_verdicts.append(Verdict(
                layer=Layer.DICTIONARY, basis=RULES["R4"].basis + "（字典层未校验）",
                raw_line=entry.raw_line, object_type=entry.object_type.value,
                code=entry.code, name=entry.name, rule_id="R4",
                confidence=CONFIDENCE_LOW, unverified=True,
                suggested_action="字典服务不可用，本条字典层未校验；暂不判码非法，待字典恢复后复核",
            ))

    # 3. 业务层
    if structure_ok:
        _outcome, area_verdicts = validate_area_consistency(entry)
        raw_verdicts.extend(area_verdicts)
        # 缺 area_code 走拒判：不判通过也不判失败，标待人工判定（spec.md §3 R5）
        if entry.object_type is ObjectType.ORG and not (entry.area_code or "").strip():
            raw_verdicts.append(Verdict(
                layer=Layer.BUSINESS, basis=RULES["R5"].basis + "（缺 area_code 拒判）",
                raw_line=entry.raw_line, object_type=entry.object_type.value,
                code=entry.code, name=entry.name, rule_id="R5",
                confidence=CONFIDENCE_LOW, status=STATUS_PENDING_MANUAL, needs_manual=True,
                suggested_action="缺机构登记地行政区划（area_code），无法判 R5 区划一致性；请补齐登记地后重跑，不由本工具猜测",
            ))
        hint = area_county_hint(entry)
        if hint and not area_verdicts:
            # 县级差异仅提示，不进主判定（通过但留痕）
            pass
        ref_verdicts = validate_referential_integrity(
            entry, ctx.known_parents or set(), ctx.parent_status or {}
        )
        raw_verdicts.extend(ref_verdicts)

    # 4. 歧义 / 版本差（注入的上下文）
    if ctx.all_entries:
        ambiguities = find_ambiguities(
            [e for e in ctx.all_entries if e.raw_line == entry.raw_line],
            [e for e in ctx.all_entries if e.raw_line != entry.raw_line],
        )
        if ambiguities:
            amb = ambiguities[0]
            raw_verdicts.append(Verdict(
                layer="歧义", basis="spec.md §5 权威数据源与实体绑定（歧义即拒绝）",
                raw_line=entry.raw_line, object_type=entry.object_type.value,
                code=entry.code, name=entry.name, confidence=CONFIDENCE_LOW,
                status=STATUS_PENDING_MANUAL, needs_manual=True, ambiguity=True,
                suggested_action=amb.describe(),
            ))

    # 版本不可比（缺 version/effective_date）：版本差 → 待人工判定
    if not (entry.version or "").strip() or not (entry.effective_date or "").strip():
        raw_verdicts.append(Verdict(
            layer=Layer.VERSION, basis=RULES["R8"].basis, raw_line=entry.raw_line,
            object_type=entry.object_type.value, code=entry.code, name=entry.name,
            rule_id="R8", confidence=CONFIDENCE_LOW, status=STATUS_PENDING_MANUAL,
            needs_manual=True, version_gap=True,
            suggested_action="版本差（一侧缺 version/effective_date，平台版本语义未公开）：待人工判定，不进入自动提交批次",
        ))

    folded = fold_attribution(raw_verdicts)
    if folded is None:
        return []
    return [folded.primary]


def judge_batch(entries: list[CatalogEntry], ctx: JudgeContext) -> list[Verdict]:
    """批量判定：先验结构层，再加 R6 顺序码冲突，逐条折叠。

    R6 是跨条目规则，先按同区划顺序码分组找出冲突行号，再把冲突判定并入
    对应条目的判定集合一起折叠。
    """
    conflict_verdicts = validate_sequence_unique(entries)
    conflict_by_line: dict[int, list[Verdict]] = {}
    for verdict in conflict_verdicts:
        conflict_by_line.setdefault(verdict.raw_line, []).append(verdict)

    batch_ctx = JudgeContext(
        dictionary=ctx.dictionary, known_parents=ctx.known_parents,
        parent_status=ctx.parent_status, category_dict=ctx.category_dict,
        all_entries=entries, dictionary_available=ctx.dictionary_available,
        model_available=ctx.model_available,
    )

    results: list[Verdict] = []
    for entry in entries:
        verdicts = judge_entry(entry, batch_ctx)
        verdicts.extend(conflict_by_line.get(entry.raw_line, []))
        folded = fold_attribution(verdicts)
        if folded is not None:
            results.append(folded.primary)
    return results


def predicted_layer(verdicts: list[Verdict]) -> str:
    """把判定映射到金标准的可判定取值域（混淆矩阵用）。"""
    if not verdicts:
        return "通过"
    primary = verdicts[0]
    if primary.ambiguity or primary.version_gap or primary.needs_manual or primary.layer == "待人工判定":
        return "待人工判定"
    return primary.layer
