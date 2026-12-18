"""Task 5：判定内核在 tests/gold/ 60 例上跑混淆矩阵，三数达标 + 误判清单落盘。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.validation.confusion import matrix_from_gold, write_reports  # noqa: E402

GOLD = ROOT / "tests" / "gold"
REPORTS = ROOT / "reports"


def test_混淆矩阵三数达标():
    matrix = matrix_from_gold(GOLD)
    assert matrix.total == 60
    assert matrix.precision >= 0.90, f"precision {matrix.precision} 未达标"
    assert matrix.recall >= 0.85, f"recall {matrix.recall} 未达标"
    assert matrix.rejection_rate / matrix.total <= 0.15, f"拒判率未达标"


def test_报告落盘含三数与误判清单():
    matrix = matrix_from_gold(GOLD)
    write_reports(matrix, REPORTS)
    assert (REPORTS / "gold-matrix.json").exists()
    assert (REPORTS / "gold-matrix.md").exists()
    assert (REPORTS / "gold-mistakes.csv").exists()
    md = (REPORTS / "gold-matrix.md").read_text(encoding="utf-8")
    assert "precision" in md and "recall" in md and "拒判率" in md


def test_全部正例未被误报():
    matrix = matrix_from_gold(GOLD)
    fp = [r for r in matrix.results if not r.is_negative and not r.correct]
    assert not fp, f"正例被误报: {[r.case_id for r in fp]}"
