"""Task 13：R6 顺序码同区划唯一性（唯一 / 冲突 / 不同区划同码不冲突）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.catalog.entities import CatalogEntry, ObjectType  # noqa: E402
from alliance_dir.validation.business import SEQ_CONFLICT_ACTION, validate_sequence_unique  # noqa: E402


def _org(code, line, area):
    return CatalogEntry(object_type=ObjectType.ORG, code=code, name=code, area_code=area, raw_line=line)


def test_唯一不报冲突():
    assert validate_sequence_unique([_org("H33010600012", 3, "330106")]) == []


def test_同区划同码冲突列出双方与行号():
    verdicts = validate_sequence_unique([
        _org("H33010600012", 3, "330106"),
        _org("H33010600012", 7, "330106"),
    ])
    assert len(verdicts) == 2
    assert all(v.suggested_action == verdicts[0].suggested_action for v in verdicts)
    assert "报文第 3 行" in verdicts[0].suggested_action
    assert "报文第 7 行" in verdicts[0].suggested_action
    assert SEQ_CONFLICT_ACTION in verdicts[0].suggested_action


def test_冲突不产出建议码值():
    verdicts = validate_sequence_unique([
        _org("H33010600012", 3, "330106"),
        _org("H33010600012", 7, "330106"),
    ])
    # 不出现「建议改为 Hxxxx」这类编造码值
    assert "建议改为" not in verdicts[0].suggested_action
    assert "应为" not in verdicts[0].suggested_action


def test_不同区划同顺序码不冲突():
    verdicts = validate_sequence_unique([
        _org("H33010600012", 3, "330106"),
        _org("H33010200012", 7, "330102"),
    ])
    assert verdicts == []
