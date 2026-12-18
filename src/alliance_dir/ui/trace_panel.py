"""步骤轨迹栏（Task 40）：按差异项反查第几步 / 哪个工具 / 报文第几行。

右侧栏渲染步骤账时间线：每步显示工具名 / 耗时 / 是否终结 / 错误码，
失败步照常显示（藏掉失败步骤等于让人误判结果）。差异表选中一行时，
本栏高亮相关步骤并给出报文行号；反查走 :meth:`TracePanel.describe_for_raw_line`。

数据源是步骤账的只读投影（普通字典），本模块不写台账、不改业务状态。
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .palette import Palette

__all__ = ["TracePanel", "TraceStep"]


class TraceStep(dict):
    """一步的展示数据（普通字典，便于直接由步骤账投影而来）。

    字段：``index`` 步序号、``tool`` 工具名、``elapsed`` 耗时文案、
    ``terminal`` 是否终结、``error`` 错误码（空串表示成功）、
    ``raw_line`` 关联报文行、``retry`` 是否可重试。
    """

    @classmethod
    def make(
        cls,
        index: int,
        tool: str,
        elapsed: str = "",
        terminal: bool = False,
        error: str = "",
        raw_line: int | None = None,
        retry: bool = False,
    ) -> "TraceStep":
        return cls(
            index=index, tool=tool, elapsed=elapsed, terminal=terminal,
            error=error, raw_line=raw_line, retry=retry,
        )


def _raw_line_from_record(record: Mapping[str, Any]) -> int | None:
    """从步骤账记录里取报文行号（入参 / 返回值都可能带）。"""
    direct = record.get("raw_line")
    if direct is not None:
        return int(direct)
    arguments = record.get("arguments") or {}
    if isinstance(arguments, Mapping) and arguments.get("raw_line") is not None:
        return int(arguments["raw_line"])
    result = record.get("result")
    if isinstance(result, Mapping) and result.get("raw_line") is not None:
        return int(result["raw_line"])
    if isinstance(result, Sequence) and not isinstance(result, (str, bytes)):
        for item in result:
            if isinstance(item, Mapping) and item.get("raw_line") is not None:
                return int(item["raw_line"])
    return None


class TracePanel(QWidget):
    """右侧步骤轨迹栏。"""

    def __init__(self, palette: Palette | None = None, parent: Any = None) -> None:
        super().__init__(parent)
        self._palette = palette or Palette()
        self._raw_lines: list[int | None] = []
        self._focused: set[int] = set()

        card = QFrame(self)
        card.setProperty("surface", "card")
        style = card.style()
        style.unpolish(card)
        style.polish(card)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(
            theme.px("space.4"),
            theme.px("space.4"),
            theme.px("space.4"),
            theme.px("space.4"),
        )
        layout.setSpacing(theme.px("space.2"))

        title = QLabel("步骤轨迹")
        title.setProperty("role", "section-title")
        self._restyle(title)

        layout.addWidget(title)
        layout.addWidget(
            self._secondary("按步骤列出调用了哪个工具、耗时多少、是否终结；失败步照常显示。")
        )

        self._list = QListWidget()
        self._list.setFocusPolicy(Qt.StrongFocus)
        self._list.setWordWrap(True)
        self._list.setMinimumWidth(theme.px("layout.sidebar") - theme.px("space.8"))
        layout.addWidget(self._list, 1)

        self._empty = self._secondary("本轮还没有运行步骤。")
        layout.addWidget(self._empty)

        self._detail = self._secondary("选中左侧差异行可反查对应步骤。")
        layout.addWidget(self._detail)

        self.set_steps([])

    # ------------------------------------------------------------------ 数据

    def set_steps(self, steps: Sequence[Mapping[str, Any]]) -> None:
        """整栏替换步骤列表（入参是普通字典投影）。"""
        self._list.clear()
        self._raw_lines = []
        for step in steps:
            item, raw_line = self._render_step(step)
            self._list.addItem(item)
            self._raw_lines.append(raw_line)
        has_steps = bool(steps)
        self._list.setVisible(has_steps)
        self._empty.setVisible(not has_steps)
        self._focused.clear()

    def set_step_records(self, records: Sequence[Mapping[str, Any]]) -> None:
        """把步骤账回放记录（``StepLedger.replay()``）投影到轨迹栏。"""
        steps: list[TraceStep] = []
        for record in records:
            elapsed_ms = float(record.get("elapsed_ms", 0) or 0)
            steps.append(TraceStep.make(
                index=int(record.get("step", 0) or 0),
                tool=str(record.get("tool", "") or ""),
                elapsed=f"{elapsed_ms:.0f}ms" if elapsed_ms else "",
                terminal=bool(record.get("is_final", False)),
                error=str(record.get("error", "") or ""),
                raw_line=_raw_line_from_record(record),
                retry=bool(record.get("retry", False)),
            ))
        self.set_steps(steps)

    def step_count(self) -> int:
        """当前渲染的步骤条数。"""
        return self._list.count()

    def step_texts(self) -> list[str]:
        """当前渲染的步骤文案（供自检核对）。"""
        return [self._list.item(i).text() for i in range(self._list.count())]

    # ------------------------------------------------------------------ 联动

    def focus_raw_line(self, raw_line: int) -> list[int]:
        """高亮与报文行相关的步骤，定位到第一条，返回命中的列表行号。"""
        hits = [i for i, line in enumerate(self._raw_lines) if line == raw_line]
        normal = QBrush(self._palette.qcolor("surface"))
        active = QBrush(self._palette.qcolor("selected"))
        for index in range(self._list.count()):
            item = self._list.item(index)
            item.setBackground(active if index in hits else normal)
        self._focused = set(hits)
        if hits:
            self._list.setCurrentRow(hits[0])
            self._detail.setText(self.describe_for_raw_line(raw_line))
        else:
            self._list.setCurrentRow(-1)
            self._detail.setText(f"报文第 {raw_line} 行：步骤账里没有对应记录。")
        return hits

    def highlighted_steps(self) -> list[int]:
        """当前高亮的列表行号（供自检）。"""
        return sorted(self._focused)

    def describe_for_raw_line(self, raw_line: int) -> str:
        """给出「第几步 / 哪个工具 / 报文第几行」的可读链路。"""
        hits = [i for i, line in enumerate(self._raw_lines) if line == raw_line]
        if not hits:
            return f"报文第 {raw_line} 行：步骤账里没有对应记录。"
        chain = [
            f"第 {self._list.item(i).data(Qt.UserRole)} 步 / "
            f"{str(self._list.item(i).text()).split(' · ')[0].split(' ', 1)[-1]}"
            for i in hits
        ]
        return " ← ".join(chain) + f"（报文第 {raw_line} 行）"

    # ------------------------------------------------------------------ 内部

    def _render_step(self, step: Mapping[str, Any]) -> tuple[QListWidgetItem, int | None]:
        index = step.get("index", 0)
        tool = step.get("tool", "")
        elapsed = step.get("elapsed", "")
        terminal = bool(step.get("terminal", False))
        error = str(step.get("error", "") or "")
        raw_line = step.get("raw_line")
        retry = bool(step.get("retry", False))

        mark = "终" if terminal else "步"
        pieces = [f"{mark} 第 {index} 步 · {tool}"]
        if elapsed:
            pieces.append(elapsed)
        if error:
            pieces.append(f"错误 {error}")
            if retry:
                pieces.append("可重试")
        if raw_line is not None:
            pieces.append(f"报文第 {int(raw_line)} 行")
        text = " · ".join(pieces)
        item = QListWidgetItem(text)
        item.setData(Qt.UserRole, index)
        item.setData(Qt.BackgroundRole, QBrush(self._palette.qcolor("surface")))
        item.setToolTip(text)
        return item, int(raw_line) if raw_line is not None else None

    def _secondary(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("role", "secondary")
        label.setWordWrap(True)
        self._restyle(label)
        return label

    @staticmethod
    def _restyle(widget: QWidget) -> None:
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)
