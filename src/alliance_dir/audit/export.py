"""整改单导出（Task 38）：CSV 差异单九列 + Markdown 台账 + 只读保证。

导出为只读动作：导出前后台账内容不变（哈希一致）。
"""

from __future__ import annotations

import csv
from pathlib import Path

from ..validation.verdicts import EXPORT_COLUMNS, Verdict

__all__ = ["export_csv", "export_markdown", "AmbiguityRow", "ManualRow"]


def export_csv(path: str | Path, verdicts: list[Verdict]) -> Path:
    """CSV 差异单，列固定九列。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(EXPORT_COLUMNS)
        for verdict in verdicts:
            writer.writerow(verdict.as_export_row())
    return target


def export_markdown(
    path: str | Path,
    verdicts: list[Verdict],
    ambiguities: list[dict] | None = None,
    manual: list[Verdict] | None = None,
    basis_index: list[str] | None = None,
) -> Path:
    """Markdown 台账：汇总数字 + 歧义清单 + 待人工判定单列 + 依据条款索引。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    layer_counts: dict[str, int] = {}
    for v in verdicts:
        layer_counts[v.layer] = layer_counts.get(v.layer, 0) + 1

    lines = [
        "# 目录差异与整改台账",
        "",
        "## 汇总数字",
        "",
        f"差异总数 {len(verdicts)}；按层：" + "、".join(
            f"{k} {n}" for k, n in sorted(layer_counts.items())
        ),
        "",
        "## 歧义清单（不自动配对，交人工核对）",
        "",
    ]
    if ambiguities:
        for a in ambiguities:
            lines.append(f"- {a.get('kind', '歧义')}：{a.get('key', '')}（报文行 {a.get('raw_lines', [])}）")
    else:
        lines.append("- 无歧义条目")
    lines += ["", "## 待人工判定（单列，不进自动提交批次）", ""]
    manual_items = manual if manual is not None else [v for v in verdicts if v.needs_manual]
    if manual_items:
        for v in manual_items:
            lines.append(f"- 报文第 {v.raw_line} 行 / {v.code}：{v.suggested_action}")
    else:
        lines.append("- 无待人工判定条目")
    lines += ["", "## 依据条款索引", ""]
    for basis in dict.fromkeys(basis_index or [v.basis for v in verdicts]):
        lines.append(f"- {basis}")
    lines += ["", "## 逐条差异", "", "| 层 | 对象 | 编码 | 报文行 | 依据 | 建议动作 |", "|---|---|---|---|---|---|"]
    for v in verdicts:
        action = v.suggested_action.replace("|", "\\|")
        lines.append(f"| {v.layer} | {v.object_type} | {v.code} | {v.raw_line} | {v.basis} | {action} |")

    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target
