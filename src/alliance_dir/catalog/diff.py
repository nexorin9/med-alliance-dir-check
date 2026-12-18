"""两侧目录配对器（Task 15）：同名多码 / 同码多名一律标「歧义」拒绝自动配对。

依据 spec.md §5「权威数据源与实体绑定」：歧义条目不产出「值不一致」结论，
只进歧义清单交人工在平台侧核对，且必须可回指两侧报文行号。
"""

from __future__ import annotations

from dataclasses import dataclass

from ..validation.verdicts import Verdict, CONFIDENCE_LOW, STATUS_PENDING_MANUAL

__all__ = [
    "Ambiguity", "PairResult", "pair_catalogs", "find_ambiguities", "ambiguities_to_verdicts",
]

BASIS = "spec.md §5 权威数据源与实体绑定（歧义即拒绝）"


@dataclass(frozen=True)
class Ambiguity:
    """一条歧义：同名多码 / 同码多名。"""

    kind: str  # "同名多码" / "同码多名"
    key: str  # 触发歧义的 name 或 code
    side: str  # local / region / both
    codes: tuple[str, ...]
    names: tuple[str, ...]
    raw_lines: tuple[int, ...]

    def describe(self) -> str:
        if self.kind == "同名多码":
            return (
                f"同名「{self.key}」对应多个编码 {self.codes}，报文行 {self.raw_lines}；"
                f"按权威绑定规则拒绝自动配对，交人工核对"
            )
        return (
            f"同码「{self.key}」对应多个名称 {self.names}，报文行 {self.raw_lines}；"
            f"按权威绑定规则拒绝自动配对，交人工核对"
        )


@dataclass
class PairResult:
    """配对结果。"""

    by_code: dict[str, object]  # code -> entry（无歧义时才进）
    ambiguities: list[Ambiguity]


def _find_side(name: str, entries: list) -> list[Ambiguity]:
    """单侧扫描：一名多码、一码多名。"""
    from collections import defaultdict

    by_name: dict[str, list] = defaultdict(list)
    by_code: dict[str, list] = defaultdict(list)
    for entry in entries:
        if entry.name:
            by_name[entry.name].append(entry)
        if entry.code:
            by_code[entry.code].append(entry)

    found: list[Ambiguity] = []
    for name, group in by_name.items():
        codes = {e.code for e in group}
        if len(codes) > 1:
            found.append(Ambiguity(
                kind="同名多码", key=name, side=name and "both" or "both",
                codes=tuple(sorted(codes)), names=(name,),
                raw_lines=tuple(e.raw_line for e in group),
            ))
    for code, group in by_code.items():
        names = {e.name for e in group if e.name}
        if len(names) > 1:
            found.append(Ambiguity(
                kind="同码多名", key=code, side="both",
                codes=(code,), names=tuple(sorted(names)),
                raw_lines=tuple(e.raw_line for e in group),
            ))
    return found


def find_ambiguities(local_entries: list, region_entries: list) -> list[Ambiguity]:
    """扫描两侧目录的全部歧义（同名多码 / 同码多名）。"""
    return _find_side("local", local_entries) + _find_side("region", region_entries)


def pair_catalogs(local_entries: list, region_entries: list) -> PairResult:
    """先按 code 配对，再按 name 配对；出现一名多码或一码多名即判歧义。

    歧义条目不进入 ``by_code``（不自动配对）。
    """
    ambiguities = find_ambiguities(local_entries, region_entries)
    ambiguous_codes = {a.key for a in ambiguities if a.kind == "同码多名"}
    ambiguous_names = {a.key for a in ambiguities if a.kind == "同名多码"}

    by_code: dict[str, object] = {}
    for entry in local_entries:
        if entry.code in ambiguous_codes or entry.name in ambiguous_names:
            continue
        by_code.setdefault(entry.code, entry)
    return PairResult(by_code=by_code, ambiguities=ambiguities)


def ambiguities_to_verdicts(ambiguities: list[Ambiguity]) -> list[Verdict]:
    """把歧义清单转成判定（单列一类，不进「值不一致」结论）。"""
    verdicts: list[Verdict] = []
    for amb in ambiguities:
        first_line = amb.raw_lines[0] if amb.raw_lines else 0
        representative_code = amb.codes[0] if amb.codes else ""
        verdicts.append(Verdict(
            layer="歧义", basis=BASIS, raw_line=first_line,
            object_type="org", code=representative_code,
            confidence=CONFIDENCE_LOW, status=STATUS_PENDING_MANUAL,
            needs_manual=True, ambiguity=True,
            suggested_action=amb.describe(),
        ))
    return verdicts
