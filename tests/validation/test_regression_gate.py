"""Task 6：回归闸门守卫——断言三数均达阈值，任一不达标则测试失败。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.validation.confusion import matrix_from_gold  # noqa: E402

GOLD = ROOT / "tests" / "gold"


def test_precision_gate():
    assert matrix_from_gold(GOLD).precision >= 0.90


def test_recall_gate():
    assert matrix_from_gold(GOLD).recall >= 0.85


def test_rejection_gate():
    m = matrix_from_gold(GOLD)
    assert m.rejection_rate / m.total <= 0.15


def test_闸门最终三数写进报告可读():
    import json
    from alliance_dir.validation.confusion import write_reports
    m = matrix_from_gold(GOLD)
    write_reports(m, ROOT / "reports")
    data = json.loads((ROOT / "reports" / "gold-matrix.json").read_text(encoding="utf-8"))
    assert data["precision"] >= 0.90 and data["recall"] >= 0.85
    assert data["rejection_rate"] <= 0.15
