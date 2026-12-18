"""Task 39：差异表接业务（排序 / 过滤 / 分页 / 数值列对齐 / 只读台账）。

守的是四条：排序按层 / 依据 / 报文行；过滤按层 / 对象类型 / 状态；
超过 200 行分页；视图层只读，渲染前后台账内容哈希不变。
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from alliance_dir.ui import theme  # noqa: E402
from alliance_dir.ui.ledger_view import load_diff_rows  # noqa: E402
from alliance_dir.ui.main_window import MainWindow  # noqa: E402
from alliance_dir.ui.table_model import DiffRow  # noqa: E402
from alliance_dir.ui.table_query import (  # noqa: E402
    PAGE_SIZE, SortKey, TableQuery, apply_query, paginate,
)
from alliance_dir.workflow.ledger import Ledger  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def app() -> QApplication:
    application = QApplication.instance() or QApplication([])
    theme.apply_theme(application)
    return application


def _row(index: int, layer: str = "结构层", status: str = "待确认") -> DiffRow:
    return DiffRow(
        layer=layer,
        object_type="org" if index % 2 else "dept",
        code=f"H330106{index:05d}",
        name=f"机构{index}",
        basis=f"医保发〔2019〕55号附件 第{index % 3 + 1}条",
        raw_line=index,
        suggested_action="核对码位",
        status=status,
    )


def test_sort_by_layer_basis_raw_line() -> None:
    rows = [_row(3, "业务层"), _row(1, "结构层"), _row(2, "字典层")]
    by_layer = apply_query(rows, TableQuery(sort_by=SortKey.LAYER))
    assert [r.layer for r in by_layer] == ["业务层", "字典层", "结构层"]

    by_basis = apply_query(rows, TableQuery(sort_by=SortKey.BASIS))
    assert [r.raw_line for r in by_basis] == [3, 1, 2]  # 第1条 < 第2条 < 第3条

    desc = apply_query(rows, TableQuery(sort_by=SortKey.RAW_LINE, ascending=False))
    assert [r.raw_line for r in desc] == [3, 2, 1]


def test_filter_by_layer_object_type_and_status() -> None:
    rows = [
        _row(1, "结构层", "待确认"),
        _row(2, "业务层", "已提交"),
        _row(3, "结构层", "已提交"),
    ]
    assert [r.raw_line for r in apply_query(rows, TableQuery(layer="结构层"))] == [1, 3]
    assert [r.raw_line for r in apply_query(rows, TableQuery(object_type="org"))] == [1, 3]
    assert [r.raw_line for r in apply_query(rows, TableQuery(status="已提交"))] == [2, 3]
    combined = apply_query(rows, TableQuery(layer="结构层", status="已提交"))
    assert [r.raw_line for r in combined] == [3]


def test_paging_over_200_rows() -> None:
    rows = [_row(i) for i in range(1, 453)]
    first = paginate(rows, TableQuery(page=1))
    assert first.total == 452
    assert first.page_count == 3
    assert len(first.rows) == PAGE_SIZE
    assert first.rows[0].raw_line == 1
    assert first.has_next and not first.has_prev
    assert "共 452 行" in first.label()

    last = paginate(rows, TableQuery(page=3))
    assert len(last.rows) == 52
    assert last.rows[-1].raw_line == 452
    assert last.has_prev and not last.has_next

    empty = paginate([], TableQuery(page=1))
    assert empty.total == 0 and empty.page_count == 1 and empty.label()


def test_numeric_column_right_align_and_tabular_font(app: QApplication) -> None:
    window = MainWindow()
    window.set_rows([_row(6)])
    alignment = window.model.data(window.model.index(0, 5), Qt.TextAlignmentRole)
    assert int(alignment) & int(Qt.AlignRight), "报文行列没右对齐"
    font = window.model.data(window.model.index(0, 5), Qt.FontRole)
    assert isinstance(font, QFont), "报文行没用等宽数字字体"
    hint = getattr(QFont, "StyleHint", None)
    if hint is not None and hasattr(hint, "TabularNumbers"):
        assert font.styleHint() == hint.TabularNumbers, "没开 tabular-nums"
    window.close()


def test_main_window_query_is_read_only(app: QApplication) -> None:
    window = MainWindow()
    window.set_rows([_row(i) for i in range(1, 230)])
    assert len(window.source_rows()) == 229
    assert len(window.model.rows()) == PAGE_SIZE
    assert "共 229 行" in window.pager_label()

    window.apply_query(TableQuery(layer="业务层", page=1))
    # 全量数据没被渲染层改掉，查询只是投影
    assert len(window.source_rows()) == 229
    assert all(r.layer == "业务层" for r in window.model.rows())
    window.close()


def test_ledger_view_selects_without_writing() -> None:
    ledger = Ledger(":memory:")
    before = ledger.content_hash()
    ledger.add_item("i1", "org", "H33010600001", 6, "结构层", "医保发〔2019〕55号附件 第一条",
                    "核对码位", "待确认")
    written_hash = ledger.content_hash()
    rows = load_diff_rows(ledger.conn, names={"H33010600001": "本院总院"})
    assert len(rows) == 1
    assert rows[0].name == "本院总院"
    assert rows[0].status == "待确认"
    assert ledger.content_hash() == written_hash
    assert ledger.content_hash() != before  # 写是 workflow 层做的，视图层没再动
    ledger.close()
