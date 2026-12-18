"""主屏骨架：差异表为唯一主角，顶部数字块、右侧步骤轨迹、底部状态条。

布局遵循「一屏一个主角」：差异表占约 2/3 宽，是屏幕上视觉权重最大的东西；
顶部三个数字块次之；右侧步骤轨迹是第三层信息层级；全屏只有一个主按钮
（「拉今日目录」）。

本文件是**骨架**：容器、状态切换、令牌取色都到位了，业务逻辑（接台账、
排序分页、提交）由后续任务往里填，视图层不写任何业务状态。
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from . import icons, states, theme
from .delegate import LayerBadgeDelegate, ObjectTypeIconDelegate, RawLineDelegate
from .palette import Palette
from .states import StateCopy
from .table_model import COLUMN_INDEX, DIFF_COLUMNS, DiffRow, DiffTableModel
from .table_query import PAGE_SIZE, SortKey, TableQuery, paginate
from .trace_panel import TracePanel
from ..workflow.state import State

__all__ = ["MainWindow", "MetricBlock", "StatePanel", "SkeletonBars"]

#: 差异表各列的初始宽度（像素）。依据条款最长，末列「建议动作」吃掉剩余宽度。
COLUMN_WIDTHS: dict[str, int] = {
    "层级": 84,
    "对象类型": 96,
    "编码": 148,
    "名称": 124,
    "依据条款": 216,
    "报文行": 96,
}


def _restyle(widget: QWidget) -> None:
    """动态属性改完要让样式重新生效。"""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)


def _label(text: str, role: str = "body", wrap: bool = False) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", role)
    label.setWordWrap(wrap)
    _restyle(label)
    return label


class MetricBlock(QFrame):
    """顶部数字块：一个数字 + 一句说明。"""

    def __init__(self, caption: str, value: str = "0", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("surface", "card")
        _restyle(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            theme.px("space.4"),
            theme.px("space.3"),
            theme.px("space.4"),
            theme.px("space.3"),
        )
        layout.setSpacing(0)

        self._value = _label(value, role="metric")
        self._caption = _label(caption, role="metric-label")
        layout.addWidget(self._value)
        layout.addWidget(self._caption)

    def set_value(self, value: str) -> None:
        self._value.setText(value)

    def value(self) -> str:
        return self._value.text()


class SkeletonBars(QWidget):
    """加载态骨架屏：几行占位条，不显示空白面板。"""

    def __init__(self, palette: Palette | None = None, rows: int = 6, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette or Palette()
        self._rows = rows
        self.setMinimumHeight(theme.px("layout.table-row") * rows)

    def paintEvent(self, event: Any) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(self._palette.resolve("border")))
        row_height = theme.px("layout.table-row")
        gap = theme.px("space.2")
        radius = theme.px("radius.sm")
        widths = (0.92, 0.66, 0.78, 0.55, 0.84, 0.61)
        for index in range(self._rows):
            ratio = widths[index % len(widths)]
            width = int(self.width() * ratio)
            top = index * (row_height + gap)
            painter.drawRoundedRect(QRect(0, top, width, row_height - gap), radius, radius)
        painter.end()


class StatePanel(QFrame):
    """状态面板：图标 + 标题 + 说明 + 下一步动作。

    颜色由 ``state`` 属性决定（``loading`` / ``empty`` / ``error``），
    样式全部来自 ``theme.qss`` 的令牌。
    """

    def __init__(
        self,
        state: str,
        icon_name: str,
        copy: StateCopy,
        action_text: str = "",
        palette: Palette | None = None,
        extra: QWidget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette or Palette()
        self.setProperty("state", state)
        _restyle(self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(
            theme.px("space.4"),
            theme.px("space.3"),
            theme.px("space.4"),
            theme.px("space.3"),
        )
        layout.setSpacing(theme.px("space.3"))

        self._icon = QLabel()
        size = theme.px("font.text-xl")
        self._icon.setPixmap(icons.icon(icon_name, self._palette.resolve("text_secondary"), size).pixmap(size))
        layout.addWidget(self._icon, 0, Qt.AlignTop)

        text_column = QVBoxLayout()
        text_column.setSpacing(theme.px("space.1"))
        self._title = _label(copy.title, role="section-title")
        self._detail = _label(copy.detail, role="secondary", wrap=True)
        text_column.addWidget(self._title)
        text_column.addWidget(self._detail)
        if extra is not None:
            text_column.addWidget(extra)
        layout.addLayout(text_column, 1)

        self._action: QPushButton | None = None
        if action_text:
            self._action = QPushButton(action_text)
            theme.set_property(self._action, "variant", "ghost")
            layout.addWidget(self._action, 0, Qt.AlignVCenter)

    def set_copy(self, copy: StateCopy) -> None:
        self._title.setText(copy.title)
        self._detail.setText(copy.detail)

    def title(self) -> str:
        return self._title.text()

    def detail(self) -> str:
        return self._detail.text()

    def action_text(self) -> str:
        return self._action.text() if self._action is not None else ""


class MainWindow(QMainWindow):
    """主屏窗口。"""

    def __init__(self, palette: Palette | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette or Palette()
        self.setWindowTitle("医联体目录逐条核查与整改系统")
        # 768 宽度也要能看：表格与轨迹栏用 splitter 伸缩，不塌成一条
        self.setMinimumSize(768, 620)

        self._all_rows: list[DiffRow] = []
        self._query = TableQuery()
        self._model = DiffTableModel()
        self._table = QTableView()
        self._trace = TracePanel(self._palette)

        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(
            theme.px("space.5"),
            theme.px("space.5"),
            theme.px("space.5"),
            theme.px("space.4"),
        )
        layout.setSpacing(theme.px("space.4"))

        layout.addLayout(self._build_header())
        layout.addLayout(self._build_metrics())

        self._splitter = QSplitter(Qt.Horizontal)
        self._splitter.addWidget(self._build_table_card())
        self._splitter.addWidget(self._trace)
        self._splitter.setStretchFactor(0, 3)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setChildrenCollapsible(False)
        layout.addWidget(self._splitter, 1)

        self.setCentralWidget(central)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("尚未运行本轮核查。点右上角「拉今日目录」开始。")

        self.set_state(states.STATE_EMPTY)

    # ------------------------------------------------------------------ 构建

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(theme.px("space.3"))

        titles = QVBoxLayout()
        titles.setSpacing(theme.px("space.1"))
        titles.addWidget(_label("医联体目录逐条核查与整改系统", role="page-title"))
        titles.addWidget(
            _label(
                "逐条列出机构 / 科室 / 人员三方标识对不上的地方，标出属于哪一层错、依据哪一条款、报文第几行。",
                role="secondary",
                wrap=True,
            )
        )
        self._progress = _label("", role="secondary", wrap=True)
        self._progress.setVisible(False)
        titles.addWidget(self._progress)
        row.addLayout(titles, 1)

        export_button = QPushButton("导出整改单")
        icon_size = theme.px("font.text-base")
        export_button.setIcon(icons.icon("download", self._palette.resolve("primary"), icon_size))
        theme.set_property(export_button, "variant", "ghost")
        row.addWidget(export_button, 0, Qt.AlignVCenter)

        pull_button = QPushButton("拉今日目录")
        pull_button.setIcon(icons.icon("refresh", self._palette.resolve("on_primary"), icon_size))
        theme.set_property(pull_button, "variant", "primary")
        row.addWidget(pull_button, 0, Qt.AlignVCenter)

        return row

    def _build_metrics(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(theme.px("space.4"))
        self._metrics: dict[str, MetricBlock] = {}
        for key, caption in (
            ("open", "未闭环差异"),
            ("submitted", "本周已提交"),
            ("receipted", "已拿回执"),
        ):
            block = MetricBlock(caption)
            self._metrics[key] = block
            row.addWidget(block, 1)
        return row

    def _build_table_card(self) -> QWidget:
        card = QFrame()
        card.setProperty("surface", "card")
        _restyle(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(
            theme.px("space.3"),
            theme.px("space.3"),
            theme.px("space.3"),
            theme.px("space.3"),
        )
        layout.setSpacing(theme.px("space.2"))

        table = self._table
        table.setModel(self._model)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.setWordWrap(False)
        table.setSelectionBehavior(QTableView.SelectRows)
        table.setSelectionMode(QTableView.SingleSelection)
        table.setEditTriggers(QTableView.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(theme.px("layout.table-row"))
        table.horizontalHeader().setHighlightSections(False)
        table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        table.horizontalHeader().setStretchLastSection(True)
        table.setFocusPolicy(Qt.StrongFocus)

        # 列宽按内容形态给死：依据条款最长，建议动作吃掉剩余宽度
        for column, width in COLUMN_WIDTHS.items():
            index = COLUMN_INDEX.get(column)
            if index is not None:
                table.setColumnWidth(index, width)

        from .delegate import install_delegates

        install_delegates(table, "层级", LayerBadgeDelegate(self._palette, table))
        install_delegates(table, "对象类型", ObjectTypeIconDelegate(self._palette, table))
        install_delegates(table, "报文行", RawLineDelegate(self._palette, table))

        header = table.horizontalHeader()
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.blockSignals(True)
        header.setSortIndicator(COLUMN_INDEX[SortKey.RAW_LINE], Qt.AscendingOrder)
        header.blockSignals(False)
        header.sortIndicatorChanged.connect(self._on_header_sort)
        table.selectionModel().selectionChanged.connect(self._on_selection_changed)

        layout.addLayout(self._build_filter_row())
        layout.addWidget(table, 1)
        layout.addLayout(self._build_pager_row())

        self._state_stack = QStackedWidget()
        self._loading_panel = StatePanel(
            states.STATE_LOADING,
            "clock",
            states.LOADING_COPY,
            action_text="",
            palette=self._palette,
            extra=SkeletonBars(self._palette, rows=3),
        )
        self._empty_panel = StatePanel(
            states.STATE_EMPTY,
            "inbox",
            states.EMPTY_COPY,
            action_text="导出整改单留档",
            palette=self._palette,
        )
        self._error_panel = StatePanel(
            states.STATE_ERROR,
            "alert-triangle",
            states.error_copy(states.KNOWN_ERROR_LAYERS[0]),
            action_text="重试本层",
            palette=self._palette,
        )
        self._ready_panel = QWidget()
        self._state_stack.addWidget(self._ready_panel)
        self._state_stack.addWidget(self._loading_panel)
        self._state_stack.addWidget(self._empty_panel)
        self._state_stack.addWidget(self._error_panel)
        layout.addWidget(self._state_stack)

        self._hint = _label("", role="secondary", wrap=True)
        layout.addWidget(self._hint)

        return card

    # ------------------------------------------------------------------ 查询

    def _build_filter_row(self) -> QHBoxLayout:
        """只读查询条：排序 / 层 / 对象类型 / 状态，全部走查询层。"""
        row = QHBoxLayout()
        row.setSpacing(theme.px("space.2"))

        self._sort_combo = QComboBox()
        self._sort_combo.addItems([SortKey.RAW_LINE, SortKey.LAYER, SortKey.BASIS])
        self._sort_combo.setToolTip("排序字段")
        self._sort_combo.currentTextChanged.connect(self._on_query_changed)

        self._order_check = QCheckBox("升序")
        self._order_check.setChecked(True)
        self._order_check.stateChanged.connect(self._on_query_changed)

        self._layer_combo = QComboBox()
        self._layer_combo.addItem("全部层级")
        self._layer_combo.addItems(["结构层", "字典层", "业务层", "版本差", "歧义"])
        self._layer_combo.currentTextChanged.connect(self._on_query_changed)

        self._object_combo = QComboBox()
        self._object_combo.addItem("全部对象")
        self._object_combo.addItems(["org", "dept", "practitioner"])
        self._object_combo.currentTextChanged.connect(self._on_query_changed)

        self._status_combo = QComboBox()
        self._status_combo.addItem("全部状态")
        self._status_combo.addItems([
            State.PENDING, State.SUBMITTED, State.RECEIPTED,
            State.CLOSED, State.REJECTED, State.IGNORED,
        ])
        self._status_combo.currentTextChanged.connect(self._on_query_changed)

        row.addWidget(_label("排序", role="metric-label"))
        row.addWidget(self._sort_combo)
        row.addWidget(self._order_check)
        row.addWidget(_label("层", role="metric-label"))
        row.addWidget(self._layer_combo)
        row.addWidget(_label("对象", role="metric-label"))
        row.addWidget(self._object_combo)
        row.addWidget(_label("状态", role="metric-label"))
        row.addWidget(self._status_combo)
        row.addStretch(1)
        return row

    def _build_pager_row(self) -> QHBoxLayout:
        """分页条：超过 200 行才翻页，空结果也给出明确数字。"""
        row = QHBoxLayout()
        row.setSpacing(theme.px("space.2"))
        self._pager_label = _label(f"第 1 / 1 页 · 共 0 行", role="metric-label")
        self._prev_button = QPushButton("上一页")
        self._next_button = QPushButton("下一页")
        for button in (self._prev_button, self._next_button):
            theme.set_property(button, "variant", "ghost")
            button.setFixedWidth(theme.px("layout.control-height-lg") * 4)
        self._prev_button.clicked.connect(self._prev_page)
        self._next_button.clicked.connect(self._next_page)
        row.addWidget(self._pager_label, 1)
        row.addWidget(self._prev_button)
        row.addWidget(self._next_button)
        return row

    def _on_query_changed(self, *_args: Any) -> None:
        self._query = TableQuery(
            sort_by=self._sort_combo.currentText(),
            ascending=self._order_check.isChecked(),
            layer="" if self._layer_combo.currentIndex() == 0 else self._layer_combo.currentText(),
            object_type="" if self._object_combo.currentIndex() == 0 else self._object_combo.currentText(),
            status="" if self._status_combo.currentIndex() == 0 else self._status_combo.currentText(),
            page=max(self._query.page, 1),
            page_size=PAGE_SIZE,
        )
        header = self._table.horizontalHeader()
        column = COLUMN_INDEX.get(self._query.sort_by)
        if column is not None and int(header.sortIndicatorSection()) != column:
            header.blockSignals(True)
            header.setSortIndicator(column, Qt.AscendingOrder if self._query.ascending else Qt.DescendingOrder)
            header.blockSignals(False)
        self._refresh_rows()

    def _on_header_sort(self, column: int, order: Qt.SortOrder) -> None:
        name = DIFF_COLUMNS[column] if 0 <= column < len(DIFF_COLUMNS) else SortKey.RAW_LINE
        if name not in (SortKey.RAW_LINE, SortKey.LAYER, SortKey.BASIS):
            return
        self._sort_combo.blockSignals(True)
        self._sort_combo.setCurrentText(name)
        self._sort_combo.blockSignals(False)
        self._order_check.blockSignals(True)
        self._order_check.setChecked(order == Qt.AscendingOrder)
        self._order_check.blockSignals(False)
        self._on_query_changed()

    def _on_selection_changed(self, *_args: Any) -> None:
        """差异表 → 步骤轨迹：选中一行就反查报文行并高亮相关步骤。"""
        selected = self._table.selectionModel().selectedRows()
        if not selected:
            return
        row = self._model.row_at(selected[0].row())
        if row is None:
            return
        hits = self._trace.focus_raw_line(row.raw_line)
        self.set_status(
            f"报文第 {row.raw_line} 行 · {self._trace.describe_for_raw_line(row.raw_line)}"
            + (f" · 命中 {len(hits)} 步" if hits else "")
        )

    def _refresh_rows(self) -> None:
        paged = paginate(self._all_rows, self._query)
        self._model.set_rows(paged.rows)
        self._pager_label.setText(paged.label())
        self._prev_button.setEnabled(paged.has_prev)
        self._next_button.setEnabled(paged.has_next)

    def _prev_page(self) -> None:
        self._query = TableQuery(**{**self._query.__dict__, "page": max(self._query.page - 1, 1)})
        self._refresh_rows()

    def _next_page(self) -> None:
        self._query = TableQuery(**{**self._query.__dict__, "page": self._query.page + 1})
        self._refresh_rows()

    def apply_query(self, query: TableQuery) -> None:
        """只读取证：外部注入查询条件，不写台账。"""
        self._query = query
        self._sort_combo.blockSignals(True)
        self._sort_combo.setCurrentText(query.sort_by)
        self._sort_combo.blockSignals(False)
        self._order_check.blockSignals(True)
        self._order_check.setChecked(query.ascending)
        self._order_check.blockSignals(False)
        self._layer_combo.blockSignals(True)
        self._layer_combo.setCurrentText(query.layer or "全部层级")
        self._layer_combo.blockSignals(False)
        self._object_combo.blockSignals(True)
        self._object_combo.setCurrentText(query.object_type or "全部对象")
        self._object_combo.blockSignals(False)
        self._status_combo.blockSignals(True)
        self._status_combo.setCurrentText(query.status or "全部状态")
        self._status_combo.blockSignals(False)
        self._refresh_rows()

    # ------------------------------------------------------------------ 状态

    def set_state(self, state: str, layer: str | None = None) -> None:
        """切换主屏状态（就绪 / 加载 / 空 / 错）。"""
        # 就绪时不留状态面板占位，表格下方不留空条
        self._state_stack.setVisible(state != states.STATE_READY)
        self._progress.setVisible(state == states.STATE_LOADING)
        if state == states.STATE_LOADING:
            copy = states.loading_copy(layer)
            self._state_stack.setCurrentWidget(self._loading_panel)
            self._loading_panel.set_copy(copy)
            self._hint.setText(copy.action)
            self._progress.setText(f"正在取「{layer or '目录'}」… {copy.action}")
        elif state == states.STATE_EMPTY:
            self._state_stack.setCurrentWidget(self._empty_panel)
            self._hint.setText("点右上角「拉今日目录」开始比对。")
        elif state == states.STATE_ERROR:
            self._state_stack.setCurrentWidget(self._error_panel)
            self._error_panel.set_copy(states.error_copy(layer or states.KNOWN_ERROR_LAYERS[0]))
            self._hint.setText("其余已取到的层照常给出判定，失败层不出结论。")
        else:
            self._state_stack.setCurrentWidget(self._ready_panel)
            self._hint.setText("")

    def current_state(self) -> str:
        """当前状态名。"""
        current = self._state_stack.currentWidget()
        if current is self._loading_panel:
            return states.STATE_LOADING
        if current is self._empty_panel:
            return states.STATE_EMPTY
        if current is self._error_panel:
            return states.STATE_ERROR
        return states.STATE_READY

    def set_rows(self, rows: Sequence[DiffRow]) -> None:
        """灌入全量差异行（只读）；实际显示由查询层决定。"""
        self._all_rows = list(rows)
        self._query = TableQuery(**{**self._query.__dict__, "page": 1})
        self._refresh_rows()
        if rows:
            self.set_state(states.STATE_READY)

    def source_rows(self) -> list[DiffRow]:
        """当前全量差异行（只读副本，供自检核对分页前的条数）。"""
        return list(self._all_rows)

    def query(self) -> TableQuery:
        """当前查询条件。"""
        return self._query

    def pager_label(self) -> str:
        """当前分页文案。"""
        return self._pager_label.text()

    def set_error_kind(self, kind: str, layer: str | None = None) -> None:
        """按四类错误（取数 / 字典 / 模型 / 提交）切换错态文案。"""
        copy = states.error_copy_for(kind, layer)
        self.set_state(states.STATE_ERROR, layer=copy.title.split("：", 1)[-1])
        self._error_panel.set_copy(copy)

    def set_loading_layer(self, layer: str) -> None:
        """更新加载态的「正在取哪一层」文案。"""
        self.set_state(states.STATE_LOADING, layer=layer)

    def set_animations_enabled(self, enabled: bool) -> None:
        """动效降级开关（关掉后三处动效时长归零）。"""
        states.set_animations_enabled(enabled)

    def set_metrics(self, metrics: Mapping[str, Any]) -> None:
        """更新顶部数字块。"""
        for key, value in metrics.items():
            block = self._metrics.get(key)
            if block is not None:
                block.set_value(str(value))

    def set_steps(self, steps: Sequence[Mapping[str, Any]]) -> None:
        """更新右侧步骤轨迹。"""
        self._trace.set_steps(steps)

    def set_status(self, text: str) -> None:
        """更新底部状态条。"""
        self.statusBar().showMessage(text)

    # ------------------------------------------------------------------ 取用

    @property
    def table(self) -> QTableView:
        return self._table

    @property
    def model(self) -> DiffTableModel:
        return self._model

    @property
    def trace(self) -> TracePanel:
        return self._trace

    @property
    def palette(self) -> Palette:
        return self._palette

    def empty_panel(self) -> StatePanel:
        return self._empty_panel

    def error_panel(self) -> StatePanel:
        return self._error_panel

    def loading_panel(self) -> StatePanel:
        return self._loading_panel
