"""差异表模型（核查类产品的主界面）。

差异表是本产品**唯一的主角**：一屏一个主角，判定与证据同屏 —— 每行自带
「是哪一层错的 · 依据哪一条 · 报文第几行」，不再另开查询页。

七列固定不变：

    层级 | 对象类型 | 编码 | 名称 | 依据条款 | 报文行 | 建议动作

模型是**只读**的：视图层不写业务状态，台账写入只走 workflow 层（任务 32 起）。
本模块不依赖判定内核，只吃普通数据行（:class:`DiffRow`），方便后续把台账
查询结果直接喂进来。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from . import theme

__all__ = [
    "DIFF_COLUMNS",
    "COLUMN_INDEX",
    "DiffRow",
    "DiffTableModel",
]


#: 差异表七列的表头文字，顺序固定
DIFF_COLUMNS: tuple[str, ...] = (
    "层级",
    "对象类型",
    "编码",
    "名称",
    "依据条款",
    "报文行",
    "建议动作",
)

#: 列名 → 列序号
COLUMN_INDEX: dict[str, int] = {name: idx for idx, name in enumerate(DIFF_COLUMNS)}

#: 数值列（等宽数字 + 右对齐）
_NUMERIC_COLUMNS: frozenset[str] = frozenset({"报文行"})

#: 码值列（等宽字体，便于逐位核对）
_MONO_COLUMNS: frozenset[str] = frozenset({"编码", "报文行"})


@dataclass(frozen=True)
class DiffRow:
    """差异表的一行（纯数据，不带业务逻辑）。

    字段与差异表七列一一对应；``status`` 是差异项状态（六态之一），
    后续由台账填。
    """

    layer: str
    object_type: str
    code: str
    name: str
    basis: str
    raw_line: int
    suggested_action: str
    status: str = "待确认"


class DiffTableModel(QAbstractTableModel):
    """差异表只读模型。"""

    #: 自定义角色：判定层（给徽标代理用）
    LayerRole = int(Qt.UserRole) + 1
    #: 自定义角色：对象类型（org / dept / practitioner）
    ObjectTypeRole = int(Qt.UserRole) + 2
    #: 自定义角色：报文行号
    RawLineRole = int(Qt.UserRole) + 3
    #: 自定义角色：差异项状态
    StatusRole = int(Qt.UserRole) + 4
    #: 自定义角色：依据条款全文
    BasisRole = int(Qt.UserRole) + 5

    def __init__(self, rows: Sequence[DiffRow] | None = None) -> None:
        super().__init__()
        self._rows: list[DiffRow] = list(rows or [])
        self._mono = theme.tabular_font(size="font.text-sm")

    # ------------------------------------------------------------------ 读

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(DIFF_COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:  # noqa: N802
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return DIFF_COLUMNS[section]
        return section + 1

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        column = DIFF_COLUMNS[index.column()]

        if role == Qt.DisplayRole:
            return self._display(row, column)
        if role == Qt.TextAlignmentRole:
            if column in _NUMERIC_COLUMNS:
                return int(Qt.AlignRight | Qt.AlignVCenter)
            return int(Qt.AlignLeft | Qt.AlignVCenter)
        if role == Qt.FontRole and column in _MONO_COLUMNS:
            return self._mono
        if role == Qt.ToolTipRole:
            return f"{row.code} {row.name}\n依据：{row.basis}\n报文第 {row.raw_line} 行"
        if role == self.LayerRole:
            return row.layer
        if role == self.ObjectTypeRole:
            return row.object_type
        if role == self.RawLineRole:
            return row.raw_line
        if role == self.StatusRole:
            return row.status
        if role == self.BasisRole:
            return row.basis
        return None

    # ------------------------------------------------------------------ 写

    def set_rows(self, rows: Sequence[DiffRow]) -> None:
        """整表替换（只读模型唯一的数据入口）。"""
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()

    def rows(self) -> list[DiffRow]:
        """取当前全部行（只读副本）。"""
        return list(self._rows)

    def row_at(self, index: int) -> DiffRow | None:
        """按行号取行（越界返回 ``None``）。"""
        if 0 <= index < len(self._rows):
            return self._rows[index]
        return None

    # -------------------------------------------------------------- 内部

    @staticmethod
    def _display(row: DiffRow, column: str) -> str:
        if column == "层级":
            return row.layer
        if column == "对象类型":
            return row.object_type
        if column == "编码":
            return row.code
        if column == "名称":
            return row.name
        if column == "依据条款":
            return row.basis
        if column == "报文行":
            return f"L{row.raw_line}"
        if column == "建议动作":
            return row.suggested_action
        return ""
