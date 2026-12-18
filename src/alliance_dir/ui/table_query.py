"""差异表查询层（Task 39）：排序 / 过滤 / 分页（只读，不改业务状态）。

把台账查询结果喂给 :class:`DiffTableModel` 之前，先在本层做排序/过滤/分页。
视图层只读，不得在渲染时改业务状态；本模块里所有 ``SELECT`` 都不带写操作。

台账 ``items`` 表没有名称列（名称属于原始目录条目），因此名称由调用方按
编码传入；缺名称时留空，不猜、不改台账。
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from .table_model import DiffRow

__all__ = [
    "PAGE_SIZE",
    "SortKey",
    "SORTABLE",
    "TableQuery",
    "PagedRows",
    "apply_query",
    "paginate",
    "rows_from_verdicts",
    "rows_from_ledger",
]

PAGE_SIZE = 200

SORTABLE = ("层级", "依据条款", "报文行")


class SortKey:
    LAYER = "层级"
    BASIS = "依据条款"
    RAW_LINE = "报文行"


@dataclass(frozen=True)
class TableQuery:
    sort_by: str = SortKey.RAW_LINE
    ascending: bool = True
    layer: str = ""          # 空 = 不过滤
    object_type: str = ""
    status: str = ""
    page: int = 1            # 1-based，0 = 不分页
    page_size: int = PAGE_SIZE

    def __post_init__(self) -> None:
        if self.sort_by not in SORTABLE:
            raise ValueError(f"不可排序字段：{self.sort_by}")
        if self.page < 0 or self.page_size < 0:
            raise ValueError("页码与每页行数不能为负")


@dataclass(frozen=True)
class PagedRows:
    """一页查询结果 + 分页信息（供主屏渲染分页条）。"""

    rows: tuple[DiffRow, ...]
    total: int
    page: int
    page_size: int

    @property
    def page_count(self) -> int:
        if self.page_size <= 0 or self.total == 0:
            return 1
        return (self.total + self.page_size - 1) // self.page_size

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.page_count

    def label(self) -> str:
        """分页条文案（空结果也给出明确数字，不留空白）。"""
        return f"第 {self.page} / {self.page_count} 页 · 共 {self.total} 行"


def apply_query(rows: Sequence[DiffRow], query: TableQuery) -> list[DiffRow]:
    """按过滤 → 排序 → 分页顺序处理（返回只读新列表）。"""
    result = list(rows)
    if query.layer:
        result = [r for r in result if r.layer == query.layer]
    if query.object_type:
        result = [r for r in result if r.object_type == query.object_type]
    if query.status:
        result = [r for r in result if r.status == query.status]

    def key(r: DiffRow):
        if query.sort_by == SortKey.LAYER:
            return (r.layer, r.raw_line)
        if query.sort_by == SortKey.BASIS:
            return (r.basis, r.raw_line)
        return (r.raw_line, r.code)

    result.sort(key=key, reverse=not query.ascending)
    if query.page > 0 and query.page_size > 0:
        start = (query.page - 1) * query.page_size
        result = result[start : start + query.page_size]
    return result


def paginate(rows: Sequence[DiffRow], query: TableQuery) -> PagedRows:
    """一次拿到当页数据与完整分页信息（视图层只读入口）。"""
    filtered = apply_query(rows, TableQuery(**{**query.__dict__, "page": 0}))
    if query.page > 0 and query.page_size > 0:
        start = (query.page - 1) * query.page_size
        page_rows = filtered[start : start + query.page_size]
        page = query.page
    else:
        page_rows = filtered
        page = 1
    return PagedRows(
        rows=tuple(page_rows), total=len(filtered), page=page,
        page_size=query.page_size if query.page > 0 else 0,
    )


def rows_from_verdicts(
    verdicts: Iterable[Any], names: Mapping[str, str] | None = None
) -> list[DiffRow]:
    """把三层校验的判定投影为差异行（只读，不改判定对象）。"""
    known = dict(names or {})
    return [
        DiffRow(
            layer=v.layer,
            object_type=v.object_type,
            code=v.code,
            name=known.get(v.code, getattr(v, "name", "") or ""),
            basis=v.basis,
            raw_line=v.raw_line,
            suggested_action=v.suggested_action,
            status=getattr(v, "status", "待确认") or "待确认",
        )
        for v in verdicts
    ]


def rows_from_ledger(
    conn: sqlite3.Connection, names: Mapping[str, str] | None = None
) -> list[DiffRow]:
    """从本机台账只读查出差异行。

    只执行 ``SELECT``；状态取自台账当前值，视图层绝不回写。
    """
    known = dict(names or {})
    cursor = conn.execute(
        "SELECT object_type, code, raw_line, layer, basis, suggested_action, status "
        "FROM items ORDER BY raw_line, code"
    )
    return [
        DiffRow(
            layer=row[3] or "",
            object_type=row[0],
            code=row[1],
            name=known.get(row[1], ""),
            basis=row[4] or "",
            raw_line=int(row[2]),
            suggested_action=row[5] or "",
            status=row[6],
        )
        for row in cursor.fetchall()
    ]
