"""Task 16：版本对齐层（版本可比 / 不可比 / 缺 effective_date，待人工判定不出站）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.catalog.entities import CatalogEntry, ObjectType  # noqa: E402
from alliance_dir.validation.version import (  # noqa: E402
    VersionOutcome, check_version_comparable, version_gap_verdict,
)


def _e(version, eff):
    return CatalogEntry(object_type=ObjectType.ORG, code="H33010600012", name="总院", version=version, effective_date=eff)


def test_版本可比():
    c = check_version_comparable(_e("v2026.11", "2026-11-22"), _e("v2026.11", "2026-11-22"))
    assert c.comparable


def test_版本不可比出版本差待人工判定():
    c = check_version_comparable(_e("v2026.11", "2026-11-22"), _e("20261122", "2026-11-22"))
    assert not c.comparable
    v = version_gap_verdict(_e("v2026.11", "2026-11-22"), c.reason)
    assert v.needs_manual and v.version_gap
    assert v.status == "待人工判定"


def test_缺effective_date不可比():
    c = check_version_comparable(_e("v2026.11", ""), _e("v2026.11", "2026-11-22"))
    assert not c.comparable
    assert "effective_date" in c.reason


def test_区域侧无对应条目不可比():
    c = check_version_comparable(_e("v2026.11", "2026-11-22"), None)
    assert not c.comparable
