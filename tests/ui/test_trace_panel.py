"""Task 40：步骤轨迹栏渲染与差异表联动。

守的是三条：步骤账条目渲染完整（工具 / 耗时 / 终结 / 错误码 / 报文行）；
选中差异项能定位到对应步骤与报文行；失败步照常显示，不隐藏。
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from alliance_dir.ui import theme  # noqa: E402
from alliance_dir.ui.main_window import MainWindow  # noqa: E402
from alliance_dir.ui.table_model import DiffRow  # noqa: E402
from alliance_dir.ui.trace_panel import TracePanel  # noqa: E402

STEPS = [
    {"index": 1, "tool": "取本院目录", "elapsed": "1.2s", "raw_line": 6},
    {"index": 2, "tool": "取区域目录", "elapsed": "0.9s", "raw_line": 7},
    {
        "index": 3, "tool": "结构层校验", "elapsed": "0.1s",
        "error": "TIMEOUT", "retry": True, "raw_line": 6,
    },
]


@pytest.fixture(scope="module")
def app() -> QApplication:
    application = QApplication.instance() or QApplication([])
    theme.apply_theme(application)
    return application


def test_trace_renders_every_element_including_failure(app: QApplication) -> None:
    panel = TracePanel()
    panel.set_steps(STEPS)
    texts = panel.step_texts()
    assert panel.step_count() == 3
    assert "第 1 步" in texts[0] and "取本院目录" in texts[0] and "1.2s" in texts[0]
    assert "报文第 7 行" in texts[1]
    assert "TIMEOUT" in texts[2], "失败步被藏起来了"
    assert "可重试" in texts[2]
    panel.close()


def test_step_ledger_records_project_to_trace(app: QApplication) -> None:
    panel = TracePanel()
    panel.set_step_records([
        {
            "step": 4, "tool": "业务层校验", "elapsed_ms": 123.0,
            "is_final": False, "error": "", "arguments": {"raw_line": 9},
        }
    ])
    assert panel.step_count() == 1
    text = panel.step_texts()[0]
    assert "第 4 步" in text and "业务层校验" in text and "123ms" in text
    assert "报文第 9 行" in text
    panel.close()


def test_selecting_diff_row_focuses_matching_steps(app: QApplication) -> None:
    window = MainWindow()
    window.set_rows([
        DiffRow("结构层", "org", "H33010600001", "本院总院", "医保发〔2019〕55号附件 第一条", 6, "核对码位"),
        DiffRow("业务层", "org", "H33010600002", "分院", "医保发〔2019〕55号附件 第二条", 7, "核对区划"),
    ])
    window.set_steps(STEPS)

    window.table.selectRow(0)
    app.processEvents()
    assert window.trace.highlighted_steps() == [0, 2], "第 6 行相关的两步没有高亮"
    assert "报文第 6 行" in window.statusBar().currentMessage()
    assert "第 1 步" in window.trace.describe_for_raw_line(6)

    window.table.selectRow(1)
    app.processEvents()
    assert window.trace.highlighted_steps() == [1]
    window.close()


def test_unknown_raw_line_says_so(app: QApplication) -> None:
    panel = TracePanel()
    panel.set_steps(STEPS)
    assert panel.focus_raw_line(999) == []
    assert "没有对应记录" in panel.describe_for_raw_line(999)
    panel.close()
