"""离屏渲染主题样张（真实运行，不是设计稿）。

这张脚本把 `design-system/tokens.json` + `src/alliance_dir/ui/theme.qss`
真正装到 Qt 上，渲染两张样张：

1. ``theme-preview-controls.png`` —— 控件与状态样张（七态里的默认 / 悬停 / 按下 /
   焦点 / 禁用 / 加载 / 空 / 错 各落一处）。
2. ``theme-preview-diff-table.png`` —— 用**真实目录导出件**跑出的差异行，套上
   差异表七列（层级 / 对象类型 / 编码 / 名称 / 依据条款 / 报文行 / 建议动作）。

两张都是 PySide6 离屏真实渲染的产物，可直接核对「令牌 → 外观」是否成立；
不是效果图，也不冒充实测截图的产品主屏（主屏截图另见任务 44）。

用法::

    QT_QPA_PLATFORM=offscreen python3 scripts/render_theme_preview.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QAbstractTableModel, Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QSizePolicy,
    QPushButton,
    QTabWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from alliance_dir.catalog.loader import load_catalog  # noqa: E402
from alliance_dir.ui import theme  # noqa: E402
from alliance_dir.validation.business import validate_area_consistency  # noqa: E402
from alliance_dir.validation.structure import validate_entry_structure  # noqa: E402

OUT_DIR = PROJECT_ROOT / "docs" / "screenshots"

#: 差异表七列（与主屏差异表列序一致）
TABLE_COLUMNS: tuple[str, ...] = (
    "层级",
    "对象类型",
    "编码",
    "名称",
    "依据条款",
    "报文行",
    "建议动作",
)


#: 保住 Python 侧模型对象，避免视图绘制时模型已被回收（PySide6 典型崩溃点）
_KEEP_ALIVE: list[QAbstractTableModel] = []


class DiffModel(QAbstractTableModel):
    """差异行只读模型（样张用；产品里的模型在界面任务里落地）。"""

    def __init__(self, rows: list[list[str]]) -> None:
        super().__init__()
        self._rows = rows
        self._mono = theme.tabular_font(size="font.text-sm")

    def rowCount(self, parent=None) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent=None) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(TABLE_COLUMNS)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.DisplayRole:
            return self._rows[index.row()][index.column()]
        if role == Qt.TextAlignmentRole and index.column() == 5:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.FontRole and index.column() == 2:
            return self._mono
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):  # noqa: N802
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return TABLE_COLUMNS[section]
        return None


def _label(text: str, **props: str) -> QLabel:
    lab = QLabel(text)
    for key, value in props.items():
        lab.setProperty(key, value)
    if "role" in props and props["role"] == "badge" or "layer" in props or "status" in props:
        # 徽标与状态标签按内容宽度显示，不被布局拉满
        lab.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    style = lab.style()
    style.unpolish(lab)
    style.polish(lab)
    return lab


def _card(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setProperty("surface", "card")
    style = frame.style()
    style.unpolish(frame)
    style.polish(frame)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(12)
    layout.addWidget(_label(title, role="section-title"))
    return frame, layout


def build_control_sheet(tokens: dict[str, str]) -> QWidget:
    """控件与状态样张。"""
    root = QWidget()
    root.setFixedSize(1180, 980)
    outer = QVBoxLayout(root)
    outer.setContentsMargins(32, 28, 32, 28)
    outer.setSpacing(20)

    outer.addWidget(_label("设计令牌样张 · 医联体目录逐条核查与整改系统", role="page-title"))
    outer.addWidget(
        _label(
            "全部控件外观由 design-system/tokens.json 注入 theme.qss 模板生成，无裸色值。",
            role="secondary",
        )
    )

    # 概览数字块
    metrics_row = QHBoxLayout()
    metrics_row.setSpacing(16)
    for value, caption in (("7", "未闭环差异"), ("3", "本周已提交"), ("2", "已拿回执")):
        block, block_layout = _card(caption)
        block_layout.removeWidget(block_layout.itemAt(0).widget())
        block_layout.addWidget(_label(value, role="metric"))
        metrics_row.addWidget(block)
    outer.addLayout(metrics_row)

    # 判定层徽标
    layer_card, layer_layout = _card("判定层徽标（色 + 文字双编码）")
    badge_row = QHBoxLayout()
    badge_row.setSpacing(8)
    for text, layer in (
        ("结构层", "structure"),
        ("字典层", "dictionary"),
        ("业务层", "business"),
        ("版本层", "version"),
    ):
        badge_row.addWidget(_label(text, role="badge", layer=layer))
    layer_layout.addLayout(badge_row)

    status_row = QHBoxLayout()
    status_row.setSpacing(8)
    for text, status in (
        ("待确认", "pending"),
        ("已提交", "submitted"),
        ("已回执", "receipted"),
        ("已闭环", "closed"),
        ("驳回待重提", "rejected"),
        ("已忽略", "ignored"),
        ("待人工判定", "pending-muted"),
    ):
        status_row.addWidget(_label(text, status=status))
    layer_layout.addLayout(status_row)
    outer.addWidget(layer_card)

    # 按钮
    button_card, button_layout = _card("按钮（每屏只允许一个 primary）")
    button_row = QHBoxLayout()
    button_row.setSpacing(8)
    primary = QPushButton("拉今日目录")
    theme.set_property(primary, "variant", "primary")
    ghost = QPushButton("导出整改单")
    theme.set_property(ghost, "variant", "ghost")
    danger = QPushButton("提交已勾选变更")
    theme.set_property(danger, "variant", "danger")
    disabled = QPushButton("提交已勾选变更")
    disabled.setEnabled(False)
    for btn in (primary, ghost, danger, disabled):
        button_row.addWidget(btn)
    button_row.addStretch(1)
    button_layout.addLayout(button_row)
    outer.addWidget(button_card)

    # 输入控件
    input_card, input_layout = _card("输入控件（默认 / 焦点 / 禁用 / 错误）")
    input_row = QHBoxLayout()
    input_row.setSpacing(12)
    normal = QLineEdit("H3301060001X")
    error = QLineEdit("H3301060001X")
    theme.set_property(error, "state", "error")
    disabled_input = QLineEdit("只读账号无提交权限")
    disabled_input.setEnabled(False)
    combo = QComboBox()
    combo.addItems(["全部", "机构", "科室", "人员"])
    for widget in (normal, error, disabled_input, combo):
        input_row.addWidget(widget)
    input_layout.addLayout(input_row)

    check_row = QHBoxLayout()
    check_row.setSpacing(16)
    checked = QCheckBox("勾选后进提交批次")
    checked.setChecked(True)
    unchecked = QCheckBox("未勾选项不出站")
    disabled_check = QCheckBox("只读账号不可提交")
    disabled_check.setEnabled(True)
    disabled_check.setEnabled(False)
    for widget in (checked, unchecked, disabled_check):
        check_row.addWidget(widget)
    check_row.addStretch(1)
    input_layout.addLayout(check_row)

    progress = QProgressBar()
    progress.setValue(42)
    progress.setFormat("正在取区域目录… 42%")
    input_layout.addWidget(progress)
    outer.addWidget(input_card)

    # 标签页 + 分组
    bottom_row = QHBoxLayout()
    bottom_row.setSpacing(16)
    tabs = QTabWidget()
    tabs.addTab(_label("待确认 2"), "待确认")
    tabs.addTab(_label("已提交 2"), "已提交")
    tabs.addTab(_label("已回执 5"), "已回执")
    tabs.addTab(_label("驳回待重提 1"), "驳回待重提")
    bottom_row.addWidget(tabs, 3)

    group = QGroupBox("步骤轨迹")
    group_layout = QVBoxLayout(group)
    for text in (
        "1 · 取本院目录 · 1.2s",
        "2 · 取区域目录 · 0.9s",
        "3 · 结构层校验 · 0.1s",
        "4 · 字典层校验 · 0.3s（版本 v2026-11-18）",
    ):
        group_layout.addWidget(_label(text, role="secondary"))
    bottom_row.addWidget(group, 2)
    outer.addLayout(bottom_row)

    outer.addWidget(
        _label(
            "状态条：本轮批次号 B20261122-03 · 幂等键 9f2c… · 首条回执 RC-20261122-0091",
            role="secondary",
        )
    )
    return root


def build_diff_table(tokens: dict[str, str]) -> QWidget:
    """差异表样张（真实导出件跑出的差异行）。"""
    load_result = load_catalog(PROJECT_ROOT / "tests" / "samples")
    names = {entry.code: entry.name for entry in load_result.entries}

    rows: list[list[str]] = []
    for entry in load_result.entries:
        for verdict in validate_entry_structure(entry):
            rows.append(
                [
                    verdict.layer,
                    verdict.object_type,
                    verdict.code,
                    names.get(verdict.code, ""),
                    verdict.basis,
                    str(verdict.raw_line),
                    verdict.suggested_action,
                ]
            )
        _, area_verdicts = validate_area_consistency(entry)
        for verdict in area_verdicts:
            rows.append(
                [
                    verdict.layer,
                    verdict.object_type,
                    verdict.code,
                    names.get(verdict.code, ""),
                    verdict.basis,
                    str(verdict.raw_line),
                    verdict.suggested_action,
                ]
            )
    if not rows:
        raise SystemExit("样例导出件没跑出差异行，无法渲染差异表样张")

    root = QWidget()
    root.setFixedSize(1280, 720)
    outer = QVBoxLayout(root)
    outer.setContentsMargins(32, 28, 32, 28)
    outer.setSpacing(16)

    header = QHBoxLayout()
    header.addWidget(_label("医联体目录逐条核查与整改系统", role="page-title"))
    header.addStretch(1)
    primary = QPushButton("拉今日目录")
    theme.set_property(primary, "variant", "primary")
    header.addWidget(primary)
    outer.addLayout(header)
    outer.addWidget(
        _label("差异 4 项待处理 · 区域目录 v2026-11-18 · 本地基准 v2026-11-11", role="secondary")
    )

    table = QTableView()
    model = DiffModel(rows)
    table.setModel(model)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(36)
    table.horizontalHeader().setHighlightSections(False)
    table.setShowGrid(False)
    table.setSelectionBehavior(QTableView.SelectRows)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(6, QHeaderView.Stretch)
    _KEEP_ALIVE.append(model)
    outer.addWidget(table, 1)

    outer.addWidget(
        _label(
            "步骤轨迹：取本院目录 1.2s → 取区域目录 0.9s → 结构层校验 0.1s → 业务层校验 0.1s",
            role="secondary",
        )
    )
    return root


def _grab(widget: QWidget, path: Path) -> None:
    widget.show()
    app = QApplication.instance()
    assert app is not None
    app.processEvents()
    widget.grab().save(str(path), "PNG")
    print(f"已渲染：{path.relative_to(PROJECT_ROOT)}")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)
    tokens = theme.load_tokens()
    theme.apply_theme(app, tokens)

    _grab(build_control_sheet(tokens), OUT_DIR / "theme-preview-controls.png")
    _grab(build_diff_table(tokens), OUT_DIR / "theme-preview-diff-table.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
