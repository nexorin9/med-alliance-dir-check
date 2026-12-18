"""Task 8：人员码与机构类别码段（五类码正例 + 类别码越界 + 字典缺失降级）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.catalog.codes import category_segment, describe_practitioner_error, split_practitioner_code  # noqa: E402
from alliance_dir.catalog.entities import CatalogEntry, ObjectType  # noqa: E402
from alliance_dir.validation.structure import (  # noqa: E402
    STRUCTURE_UNVERIFIED, validate_category_code,
)

CATEGORY_DICT = {"01", "02", "11", "21"}


@pytest.mark.parametrize("code,kind", [
    ("D330106000123", "医师"),
    ("N330106000125", "护士"),
    ("Y330106000126", "药师"),
    ("S33010601123", "系统单位"),
    ("E330106011234", "系统工作人员"),
])
def test_五类码各一正例(code, kind):
    parts = split_practitioner_code(code)
    assert parts.kind == kind
    assert describe_practitioner_error(code) is None


def test_S码类别码段取第8到9位():
    assert category_segment("S33010601123") == "01"
    assert category_segment("E330106213456") == "21"
    assert category_segment("D330106000123") is None


def test_类别码越界判非法():
    entry = CatalogEntry(object_type=ObjectType.PRACTITIONER, code="S33010699123", name="越界类别")
    verdict = validate_category_code(entry, CATEGORY_DICT)
    assert verdict is not None
    assert "类别码段" in verdict.suggested_action
    assert not verdict.unverified


def test_类别码字典缺失降级为未校验():
    entry = CatalogEntry(object_type=ObjectType.PRACTITIONER, code="S33010699123", name="越界类别")
    verdict = validate_category_code(entry, None)
    assert verdict is not None
    assert verdict.unverified
    assert "未校验" in verdict.suggested_action
    assert STRUCTURE_UNVERIFIED in verdict.basis


def test_人员码非法前缀与非数字():
    assert describe_practitioner_error("Z330106000123") is not None
    assert describe_practitioner_error("D33010600012A") is not None
