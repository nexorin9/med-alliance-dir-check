"""Task 6：金标准回归闸门（一条命令跑 60 例，输出三数 + 逐条失败清单）。

用法：python scripts/run_gold_regression.py
退出码 0 = 三数达阈值；1 = 未达标。报告落 reports/gold-matrix.*。
阈值：precision ≥ 0.90 / recall ≥ 0.85 / 拒判率 ≤ 0.15。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from alliance_dir.validation.confusion import matrix_from_gold, write_reports  # noqa: E402

PRECISION_MIN = 0.90
RECALL_MIN = 0.85
REJECTION_MAX = 0.15


def main() -> int:
    matrix = matrix_from_gold(ROOT / "tests" / "gold")
    write_reports(matrix, ROOT / "reports")
    rejection = matrix.rejection_rate / matrix.total

    print("金标准回归闸门 · 60 例")
    print(f"  precision  {matrix.precision:.3f}  (门槛 ≥ {PRECISION_MIN})")
    print(f"  recall     {matrix.recall:.3f}  (门槛 ≥ {RECALL_MIN})")
    print(f"  拒判率     {rejection:.3f}  (门槛 ≤ {REJECTION_MAX}, {matrix.rejection_rate}/{matrix.total})")
    print(f"  混淆矩阵   TP={matrix.tp} FP={matrix.fp} TN={matrix.tn} FN={matrix.fn}")

    failed = [r for r in matrix.results if not r.correct]
    if failed:
        print(f"  逐条失败   {len(failed)} 条：")
        for r in failed:
            print(f"    {r.case_id} 期望={r.expected} 预测={r.predicted} ({r.note})")
    else:
        print("  逐条失败   无（60/60 判对）")

    ok = (
        matrix.precision >= PRECISION_MIN
        and matrix.recall >= RECALL_MIN
        and rejection <= REJECTION_MAX
    )
    print(f"  结论       {'三数达标，闸门通过' if ok else '未达标，闸门拒绝'}")
    print(f"  报告       reports/gold-matrix.json / .md / gold-mistakes.csv")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
