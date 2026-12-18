"""Task 9：行政区划段省/市/县三级比对算子（3 不一致 + 1 缺字段拒判 + 1 一致）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.validation.area import (  # noqa: E402
    city_segment, compare_area, compare_city, county_segment, split_area,
)
from alliance_dir.catalog.entities import CatalogEntry, ObjectType  # noqa: E402
from alliance_dir.validation.business import AreaVerdictOutcome, validate_area_consistency  # noqa: E402


@pytest.mark.parametrize("left,right,level", [
    ("330106", "440106", "省"),
    ("330106", "330206", "市"),
    ("330106", "330108", "县"),
])
def test_三级不一致指出级别(left, right, level):
    mismatch = compare_area(left, right)
    assert mismatch is not None
    assert mismatch.level == level
    assert level in mismatch.describe()


def test_完全一致返回None():
    assert compare_area("330106", "330106") is None


def test_市区县段提取():
    assert city_segment("330106") == "3301"
    assert county_segment("330106") == "06"
    assert compare_city("330106", "330199") is True
    assert compare_city("330106", "330206") is False


def test_缺area_code产出拒判而非不一致():
    entry = CatalogEntry(object_type=ObjectType.ORG, code="H33010600012", name="总院", area_code="")
    outcome, verdicts = validate_area_consistency(entry)
    assert outcome == AreaVerdictOutcome.UNDECIDABLE
    assert verdicts == []


def test_split_area非法输入抛错():
    with pytest.raises(ValueError):
        split_area("33010")
