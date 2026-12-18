"""Task 15：歧义拒绝（同名多码 / 同码多名 / 无歧义正常配对）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.catalog.diff import (  # noqa: E402
    ambiguities_to_verdicts, find_ambiguities, pair_catalogs,
)
from alliance_dir.catalog.entities import CatalogEntry, ObjectType  # noqa: E402


def _e(code, name, line):
    return CatalogEntry(object_type=ObjectType.ORG, code=code, name=name, raw_line=line)


def test_同名多码():
    amb = find_ambiguities([_e("H33010600029", "同名机构", 3), _e("H33010600030", "同名机构", 7)], [])
    assert any(a.kind == "同名多码" for a in amb)
    v = ambiguities_to_verdicts(amb)
    assert all(x.ambiguity and x.needs_manual for x in v)
    assert all("报文行" in x.suggested_action for x in v)


def test_同码多名():
    amb = find_ambiguities([_e("H33010600012", "本院总院", 3), _e("H33010600012", "总院分院", 7)], [])
    assert any(a.kind == "同码多名" for a in amb)


def test_无歧义正常配对():
    result = pair_catalogs(
        [_e("H33010600012", "本院总院", 3)],
        [_e("H33010600012", "本院总院", 20)],
    )
    assert not result.ambiguities
    assert "H33010600012" in result.by_code


def test_歧义条目不进值不一致配对():
    result = pair_catalogs(
        [_e("H33010600029", "同名机构", 3), _e("H33010600030", "同名机构", 7)], []
    )
    assert result.ambiguities
    assert result.by_code == {}
