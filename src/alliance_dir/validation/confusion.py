"""混淆矩阵 harness（Task 5）：在 tests/gold/ 60 例上跑判定内核，
输出 precision / recall / 拒判率与逐条误判清单。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .dictionary import DictionaryStore
from .engine import JudgeContext, entry_from_dict, judge_batch, judge_entry, predicted_layer
from .verdicts import Verdict

__all__ = ["CaseResult", "ConfusionMatrix", "matrix_from_gold", "write_reports"]


@dataclass
class CaseResult:
    case_id: str
    expected: str
    predicted: str
    is_negative: bool
    correct: bool
    note: str = ""


@dataclass
class ConfusionMatrix:
    total: int
    tp: int
    fp: int
    tn: int
    fn: int
    precision: float
    recall: float
    rejection_rate: int
    results: list[CaseResult]

    def as_dict(self) -> dict:
        return {
            "total": self.total, "tp": self.tp, "fp": self.fp, "tn": self.tn, "fn": self.fn,
            "precision": round(self.precision, 4), "recall": round(self.recall, 4),
            "rejection_rate": round(self.rejection_rate / self.total, 4) if self.total else 0.0,
            "rejection_count": self.rejection_rate,
        }


def _ctx_for(case: dict) -> JudgeContext:
    inp = case["input"]
    store = DictionaryStore()
    store.seed(inp.get("dictionary_codes", []), version="gold-local")
    return JudgeContext(
        dictionary=store,
        known_parents=set(inp.get("known_parents", [])),
        parent_status=inp.get("parent_status", {}),
        all_entries=[entry_from_dict(e) for e in inp.get("all_entries", [])],
        dictionary_available=True,
        model_available=True,
    )


def matrix_from_gold(gold_dir: str | Path) -> ConfusionMatrix:
    """对每个 case 跑判定内核，聚合混淆矩阵。

    二值化口径：负样本 = should flag（is_negative）；预测为「非通过」= flagged。
    「待人工判定」单独计入拒判率（不进 precision/recall 的 TP）。
    """
    gold_dir = Path(gold_dir)
    cases = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(gold_dir.glob("*.json"))]

    results: list[CaseResult] = []
    for case in cases:
        entry = entry_from_dict(case["input"]["entry"])
        ctx = _ctx_for(case)
        # 多条目 case（歧义 / 顺序码冲突）用 all_entries 作为整批判定，
        # 再按报文行号取回本 case 条目的判定；单条目直接判。
        batch = ctx.all_entries if ctx.all_entries else [entry]
        if len(batch) > 1:
            batch_verdicts = judge_batch(batch, ctx)
            mine = [v for v in batch_verdicts if v.raw_line == entry.raw_line]
            verdicts = mine
        else:
            verdicts = judge_entry(entry, ctx)
        predicted = predicted_layer(verdicts)
        expected = case["expected_verdict"]
        is_neg = case["is_negative"]

        if expected == "待人工判定":
            # 拒判类：预测也为待人工判定视为正确拒绝
            correct = predicted == "待人工判定"
        else:
            expected_flag = expected != "通过"
            predicted_flag = predicted != "通过"
            correct = expected_flag == predicted_flag

        results.append(CaseResult(
            case_id=case["case_id"], expected=expected, predicted=predicted,
            is_negative=is_neg, correct=correct, note=case.get("note", ""),
        ))

    tp = sum(1 for r in results if r.is_negative and r.predicted not in ("通过", "待人工判定") and r.correct)
    fp = sum(1 for r in results if not r.is_negative and r.predicted != "通过" and not r.correct)
    tn = sum(1 for r in results if not r.is_negative and r.predicted == "通过" and r.correct)
    fn = sum(1 for r in results if r.is_negative and r.predicted == "通过" and not r.correct)
    # 拒判类：expected=待人工判定 且 predicted=待人工判定 计入正确拒绝（TN 语义）
    correct_rejects = sum(
        1 for r in results if r.expected == "待人工判定" and r.predicted == "待人工判定"
    )
    tn += correct_rejects

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    rejection_rate = sum(1 for r in results if r.predicted == "待人工判定")

    return ConfusionMatrix(
        total=len(results), tp=tp, fp=fp, tn=tn, fn=fn,
        precision=precision, recall=recall, rejection_rate=rejection_rate,
        results=results,
    )


def write_reports(matrix: ConfusionMatrix, reports_dir: str | Path) -> None:
    """落 reports/gold-matrix.json / .md / gold-mistakes.csv。"""
    import csv

    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "gold-matrix.json").write_text(
        json.dumps(matrix.as_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# 判定内核 · 金标准混淆矩阵",
        "",
        "门槛：precision ≥ 0.90 / recall ≥ 0.85 / 拒判率 ≤ 0.15",
        "",
        "| 指标 | 实测 | 门槛 | 结论 |",
        "|---|---|---|---|",
        f"| precision | {matrix.precision:.3f} | ≥ 0.90 | {'通过' if matrix.precision >= 0.90 else '未达标'} |",
        f"| recall | {matrix.recall:.3f} | ≥ 0.85 | {'通过' if matrix.recall >= 0.85 else '未达标'} |",
        f"| 拒判率 | {matrix.rejection_rate / matrix.total:.3f} | ≤ 0.15 | {'通过' if matrix.rejection_rate / matrix.total <= 0.15 else '未达标'} |",
        "",
        f"样本数 {matrix.total}，TP={matrix.tp} FP={matrix.fp} TN={matrix.tn} FN={matrix.fn}，"
        f"拒判 {matrix.rejection_rate} 条。",
        "",
        "## 逐条结果",
        "",
        "| case_id | expected | predicted | 正确 |",
        "|---|---|---|---|",
    ]
    for r in matrix.results:
        lines.append(f"| {r.case_id} | {r.expected} | {r.predicted} | {'是' if r.correct else '否'} |")
    (reports_dir / "gold-matrix.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    with (reports_dir / "gold-mistakes.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["case_id", "expected", "predicted", "is_negative", "note"])
        for r in matrix.results:
            if not r.correct:
                writer.writerow([r.case_id, r.expected, r.predicted, r.is_negative, r.note])
