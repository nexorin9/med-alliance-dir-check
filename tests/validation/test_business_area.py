"""Task 12：R5 行政区划段一致性（通过 / 市级不一致 / 缺 area_code 拒判 / 县级差异提示）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.catalog.entities import CatalogEntry, ObjectType  # noqa: E402
from alliance_dir.validation.business import (  # noqa: E402
    AreaVerdictOutcome, area_county_hint, validate_area_consistency,
)


def _entry(code, area):
    return CatalogEntry(object_type=ObjectType.ORG, code=code, name="总院", area_code=area)


def test_通过():
    outcome, verdicts = validate_area_consistency(_entry("H33010600012", "330106"))
    assert outcome == AreaVerdictOutcome.PASSED and not verdicts


def test_市级不一致判失败并指明两侧值():
    outcome, verdicts = validate_area_consistency(_entry("H33010600012", "330202"))
    assert outcome == AreaVerdictOutcome.FAILED
    assert "市级" in verdicts[0].suggested_action
    assert "01" in verdicts[0].suggested_action and "02" in verdicts[0].suggested_action


def test_缺area_code拒判():
    outcome, verdicts = validate_area_consistency(_entry("H33010600012", ""))
    assert outcome == AreaVerdictOutcome.UNDECIDABLE and not verdicts


def test_同市不同县仅提示():
    hint = area_county_hint(_entry("H33010600012", "330108"))
    assert hint is not None and "县级登记差异" in hint
    outcome, verdicts = validate_area_consistency(_entry("H33010600012", "330108"))
    assert outcome == AreaVerdictOutcome.COUNTY_HINT  # R5 市级一致，仅留县级提示，不判失败
