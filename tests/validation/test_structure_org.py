"""Task 7：结构层机构码 12 位切分边界用例（≥8 条，四类错误）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.catalog.codes import OrgCodeFormatError, describe_org_code_error, split_org_code  # noqa: E402


@pytest.mark.parametrize("code,position,expected,actual", [
    ("", 1, "12 位机构码", "（空）"),                    # 空
    ("X33010600012", 1, "字母 H", "X"),                  # 前缀错
    ("H3301060001", 12, "12 位", "11 位"),               # 长度 11
    ("H330106000123", 12, "12 位", "13 位"),             # 长度 13
    ("H3301060001X", 12, "数字 0-9", "X"),               # 非数字
    ("H330106000１2", 11, "数字 0-9", "１"),             # 全角数字（第 11 位）
    ("H33010600 012", 12, "12 位", "13 位"),             # 混入空格导致长度 13
    ("h33010600012", 1, "字母 H", "h"),                  # 小写前缀
])
def test_机构码非法报出位置期望实际(code, position, expected, actual):
    err = describe_org_code_error(code)
    assert isinstance(err, OrgCodeFormatError)
    assert err.position == position
    assert expected in err.expected
    assert err.actual == actual


def test_合法机构码切分区划与顺序码():
    parts = split_org_code("H33010600012")
    assert parts.area_code == "330106"
    assert parts.sequence == "00012"
    assert parts.full == "H33010600012"


def test_区划段全零与顺序码全零仍可通过结构层():
    # 结构层只判位段与字符集；全零的语义问题归业务层/字典层
    assert describe_org_code_error("H00000000000") is None
    assert describe_org_code_error("H33010600000") is None


def test_错误信息三要素齐全():
    err = describe_org_code_error("H3301060001X")
    assert err.position and err.expected and err.actual
    msg = str(err)
    assert "第 12 位" in msg
