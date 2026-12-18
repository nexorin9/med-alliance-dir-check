"""判定结果与整改单落盘。

一条判定 = 「层 + 依据 + 报文行号 + 建议动作」四件套，
依据必须能直接回指官方条款，报文行号必须能回指原始导出行。

扩展字段（置信度 / 状态 / 次要依据 / 规则号）支撑归因折叠与整改单导出，
同时保留 :data:`VERDICT_COLUMNS` 六列 CSV 供竖切命令向下兼容。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "Verdict",
    "VERDICT_COLUMNS",
    "EXPORT_COLUMNS",
    "write_verdicts_csv",
    "CONFIDENCE_HIGH",
    "CONFIDENCE_MEDIUM",
    "CONFIDENCE_LOW",
    "STATUS_PENDING",
    "STATUS_PENDING_MANUAL",
]

#: 竖切命令的六列整改单（向后兼容）
VERDICT_COLUMNS: tuple[str, ...] = (
    "layer",
    "basis",
    "raw_line",
    "object_type",
    "code",
    "suggested_action",
)

#: 完整整改单九列（audit/export.py 使用，spec.md §10）
EXPORT_COLUMNS: tuple[str, ...] = (
    "层",
    "对象类型",
    "编码",
    "名称",
    "依据条款",
    "报文行号",
    "建议动作",
    "置信度",
    "状态",
)

CONFIDENCE_HIGH = "高"
CONFIDENCE_MEDIUM = "中"
CONFIDENCE_LOW = "低"

STATUS_PENDING = "待确认"
STATUS_PENDING_MANUAL = "待人工判定"


@dataclass(frozen=True)
class Verdict:
    """一条差异判定。

    必填六字段与竖切产物一致；可选字段支撑三层校验、归因折叠与状态流转。
    """

    layer: str
    basis: str
    raw_line: int
    object_type: str
    code: str
    suggested_action: str
    name: str = ""
    rule_id: str = ""
    confidence: str = CONFIDENCE_HIGH
    status: str = STATUS_PENDING
    secondary_basis: tuple[str, ...] = field(default_factory=tuple)
    needs_manual: bool = False
    ambiguity: bool = False
    version_gap: bool = False
    unverified: bool = False

    def as_row(self) -> list[str]:
        """六列 CSV 行（向后兼容竖切命令）。"""
        return [
            self.layer,
            self.basis,
            str(self.raw_line),
            self.object_type,
            self.code,
            self.suggested_action,
        ]

    def as_export_row(self) -> list[str]:
        """九列整改单行（audit/export.py 使用）。"""
        return [
            self.layer,
            self.object_type,
            self.code,
            self.name,
            self.basis,
            str(self.raw_line),
            self.suggested_action,
            self.confidence,
            self.status,
        ]


def write_verdicts_csv(path: str | Path, verdicts: list[Verdict]) -> Path:
    """把判定写成六列 CSV 整改单。

    用 ``utf-8-sig`` 落盘：院内同事多用 Excel 直接打开，带 BOM 不会中文乱码。
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(VERDICT_COLUMNS)
        for verdict in verdicts:
            writer.writerow(verdict.as_row())
    return target
