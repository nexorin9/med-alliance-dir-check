"""归因折叠（Task 17）。

一条码可能同时结构非法、字典缺失、区划错位；归因折叠按固定优先级
（结构层 > 字典层 > 业务层 > 版本层）选一条主归因并把其余保留为次要依据，
置信度随命中层数衰减。

「判不了」三类（改名无历史 / 平台自由文本报错归属 / 顺序码应是多少）
走待人工判定，不伪装成可判定。
"""

from __future__ import annotations

from dataclasses import dataclass

from .rules import LAYER_PRIORITY, Layer
from .verdicts import (
    Verdict, CONFIDENCE_HIGH, CONFIDENCE_MEDIUM, CONFIDENCE_LOW, STATUS_PENDING_MANUAL,
)

__all__ = [
    "FoldedAttribution", "fold_attribution", "unjudgeable_verdict", "UNJUDGEABLE_KINDS",
]

#: 三类「判不了」
UNJUDGEABLE_KINDS = ("改名无历史", "平台自由文本报错归属", "顺序码应是多少")


@dataclass(frozen=True)
class FoldedAttribution:
    """折叠后的主归因。"""

    primary: Verdict
    secondary_basis: tuple[str, ...]
    hit_layers: tuple[str, ...]
    confidence: str


def fold_attribution(verdicts: list[Verdict]) -> FoldedAttribution | None:
    """把一组判定折叠成一条主归因。

    * 主归因 = 命中最髙优先级层的一条（同层取第一条）；
    * 次要依据 = 其余判定的「层 + 依据」文本；
    * 置信度：主归因唯一=高；同时命中多层=中；含待人工判定=低并强制人工。
    """
    if not verdicts:
        return None

    # 主层：按优先级找第一个有判定的层；歧义/版本层放最后
    layer_rank = {name: index for index, name in enumerate(LAYER_PRIORITY)}
    rank = lambda v: layer_rank.get(v.layer, len(LAYER_PRIORITY))
    ordered = sorted(verdicts, key=rank)
    primary = ordered[0]

    # 命中层按优先级排序（与主归因一致），便于阅读与对照
    hit_layers = tuple(dict.fromkeys(v.layer for v in ordered))
    secondary = tuple(
        f"{v.layer}：{v.basis}" for v in ordered[1:] if v.basis != primary.basis
    )

    any_manual = any(v.needs_manual or v.status == STATUS_PENDING_MANUAL for v in verdicts)
    ambiguity_or_version = any(v.ambiguity or v.version_gap for v in verdicts)
    if any_manual or ambiguity_or_version:
        confidence = CONFIDENCE_LOW
    elif len(hit_layers) > 1:
        confidence = CONFIDENCE_MEDIUM
    else:
        confidence = CONFIDENCE_HIGH

    merged = replace_primary(primary, hit_layers, secondary, confidence, any_manual or ambiguity_or_version)
    return FoldedAttribution(
        primary=merged,
        secondary_basis=secondary,
        hit_layers=hit_layers,
        confidence=confidence,
    )


def replace_primary(
    primary: Verdict,
    hit_layers: tuple[str, ...],
    secondary: tuple[str, ...],
    confidence: str,
    force_manual: bool,
) -> Verdict:
    """把折叠信息写回主归因（保留其余字段）。"""
    status = STATUS_PENDING_MANUAL if force_manual else primary.status
    action = primary.suggested_action
    if secondary:
        action = action + "；次要依据：" + "；".join(secondary)
    return Verdict(
        layer=primary.layer, basis=primary.basis, raw_line=primary.raw_line,
        object_type=primary.object_type, code=primary.code, name=primary.name,
        rule_id=primary.rule_id, confidence=confidence, status=status,
        secondary_basis=secondary, needs_manual=force_manual or primary.needs_manual,
        ambiguity=primary.ambiguity, version_gap=primary.version_gap,
        unverified=primary.unverified, suggested_action=action,
    )


def unjudgeable_verdict(
    kind: str, raw_line: int, object_type: str, code: str, detail: str = "",
) -> Verdict:
    """产出一条「判不了」的待人工判定（不伪装成可判定）。"""
    if kind not in UNJUDGEABLE_KINDS:
        raise ValueError(f"未知判不了类型 {kind}，应为 {UNJUDGEABLE_KINDS}")
    reason_map = {
        "改名无历史": "平台无改名历史，无法判断是否改名",
        "平台自由文本报错归属": "平台仅给自由文本报错，无法确定归属层，模型给候选、置信不足强制人工",
        "顺序码应是多少": "顺序码该是多少属判不了，仅报冲突不编造码值",
    }
    return Verdict(
        layer="待人工判定", basis=f"{reason_map[kind]}（不伪装成可判定）",
        raw_line=raw_line, object_type=object_type, code=code,
        confidence=CONFIDENCE_LOW, status=STATUS_PENDING_MANUAL, needs_manual=True,
        suggested_action=f"{reason_map[kind]}；{detail}请人工判定，不由本工具给结论".rstrip("；"),
    )
