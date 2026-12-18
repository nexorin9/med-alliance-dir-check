"""Task 18：协议契约 + 错误码枚举 + 快照字段 + 缺列显式报错。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.adapters.base import (  # noqa: E402
    AdapterError, DirectorySnapshot, ErrorCodes, SOURCE_KINDS, require_fields,
)


def test_错误码枚举齐全():
    for name in ("CONNECTION_FAILED", "MISSING_COLUMN", "ENCODING_ERROR", "PERMISSION_DENIED",
                 "TIMEOUT", "MALFORMED_MESSAGE", "INVALID_CREDENTIAL"):
        assert getattr(ErrorCodes, name)


def test_快照字段齐全():
    snap = DirectorySnapshot.now("v1", "2026-11-22", "region_api", 10)
    d = snap.to_dict()
    assert {"version", "effective_date", "fetched_at", "source_kind", "item_count"} <= set(d)
    assert d["source_kind"] == "region_api"


def test_四种来源标记():
    assert set(SOURCE_KINDS) == {"his_view", "file_drop", "region_api", "public_dataset"}


def test_缺列抛缺列错误码而非默认值():
    with pytest.raises(AdapterError) as exc:
        require_fields({"object_type": "org", "code": "H1", "name": "总院"})
    assert exc.value.code == ErrorCodes.MISSING_COLUMN
    assert "缺列" in exc.value.message


def test_可空字段允许为None但键必须存在():
    record = {
        "object_type": "org", "code": "H1", "name": "总院", "parent_code": None,
        "status": "active", "org_level": None, "area_code": None,
        "version": "v1", "effective_date": "2026-11-22", "raw_line": 3,
    }
    require_fields(record)  # 不抛错
