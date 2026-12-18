"""Task 19：HIS 只读视图（正常 + 连不上/缺列/编码错/无权限四失败路径）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.adapters.base import AdapterError, ErrorCodes  # noqa: E402
from alliance_dir.adapters.db_view import DbViewSource  # noqa: E402


def _row():
    return {
        "org_code": "H33010600012", "org_name": "本院总院", "area_code": "330106",
        "org_level": "4", "status": "active", "version": "v1", "effective_date": "2026-11-22",
    }


def test_正常读取():
    src = DbViewSource(dsn="sqlite://test", driver=lambda sql: [_row()] if "org" in sql else [])
    entries = src.fetch()
    assert any(e.code == "H33010600012" and e.name == "本院总院" for e in entries)


def test_连不上():
    def driver(sql):
        raise ConnectionError("host unreachable")
    src = DbViewSource(dsn="x", driver=driver)
    with pytest.raises(AdapterError) as e:
        src.fetch()
    assert e.value.code == ErrorCodes.CONNECTION_FAILED


def test_字段改名缺列():
    row = _row()
    del row["org_code"]
    src = DbViewSource(dsn="x", driver=lambda sql: [row] if "org" in sql else [])
    with pytest.raises(AdapterError) as e:
        src.fetch()
    assert e.value.code == ErrorCodes.MISSING_COLUMN


def test_编码非UTF8():
    def driver(sql):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad byte")
    src = DbViewSource(dsn="x", driver=driver)
    with pytest.raises(AdapterError) as e:
        src.fetch()
    assert e.value.code == ErrorCodes.ENCODING_ERROR


def test_无权限():
    def driver(sql):
        raise PermissionError("read-only account denied")
    src = DbViewSource(dsn="x", driver=driver)
    with pytest.raises(AdapterError) as e:
        src.fetch()
    assert e.value.code == ErrorCodes.PERMISSION_DENIED


def test_驱动缺失显式不可用():
    src = DbViewSource(dsn="x", driver=None)
    with pytest.raises(AdapterError) as e:
        src.fetch()
    assert e.value.code == ErrorCodes.SHAPE_UNAVAILABLE
