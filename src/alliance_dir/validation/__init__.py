"""三层校验与判定输出。"""

from .area import AreaMismatch, AreaParts, compare_area, split_area
from .business import AreaVerdictOutcome, validate_area_consistency
from .rules import RULES, Layer, Rule
from .structure import validate_entry_structure
from .verdicts import VERDICT_COLUMNS, Verdict, write_verdicts_csv

__all__ = [
    "AreaMismatch",
    "AreaParts",
    "compare_area",
    "split_area",
    "AreaVerdictOutcome",
    "validate_area_consistency",
    "RULES",
    "Layer",
    "Rule",
    "validate_entry_structure",
    "VERDICT_COLUMNS",
    "Verdict",
    "write_verdicts_csv",
]
