"""Task 14：R7 引用完整性（父节点缺失 / 停用 / 完整 / 科室不判码结构）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.catalog.entities import CatalogEntry, ObjectType  # noqa: E402
from alliance_dir.validation.business import validate_referential_integrity  # noqa: E402
from alliance_dir.validation.structure import validate_entry_structure  # noqa: E402

KNOWN = {"H33010600012"}
STATUS = {"H33010600012": "active", "H33010600099": "inactive"}


def _dept(parent):
    return CatalogEntry(object_type=ObjectType.DEPT, code="KS330106001", name="心血管内科", parent_code=parent, raw_line=5)


def test_父节点缺失():
    v = validate_referential_integrity(_dept("H99999999999"), KNOWN, STATUS)
    assert v and "父节点缺失" in v[0].suggested_action


def test_父节点停用():
    v = validate_referential_integrity(_dept("H33010600099"), KNOWN | {"H33010600099"}, STATUS)
    assert v and "父节点已停用" in v[0].suggested_action


def test_引用完整():
    assert validate_referential_integrity(_dept("H33010600012"), KNOWN, STATUS) == []


def test_科室不判码结构():
    # 科室码不是机构码格式，结构层应跳过（资产层未覆盖）
    assert validate_entry_structure(_dept("H33010600012")) == []
