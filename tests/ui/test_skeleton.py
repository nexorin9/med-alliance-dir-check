"""主屏骨架自检：七态齐备、文案不为空、令牌全部可解析。

守的是四条：

1. **七态齐备** —— 每个可交互控件都有默认 / 悬停 / 按下 / 焦点可见 / 禁用，
   并且加载 / 空 / 错三种容器在样式表里都有落点；
2. **文案不为空** —— 空态与错态必须说清「现在怎么了」和「下一步点哪里」，
   错态还必须点名是哪一层失败；
3. **令牌全部可解析** —— 界面代码里引用的每个令牌键都存在，界面代码里不出现
   裸色值 / 裸字号；
4. **骨架能真跑起来** —— 主屏离屏渲染出非空图像，七列、三个数字块、
   状态条、状态切换都在。

守不住任何一条，界面就会退回「像半成品」的默认样式。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from alliance_dir.ui import icons, states, theme  # noqa: E402
from alliance_dir.ui.delegate import LAYER_STYLES  # noqa: E402
from alliance_dir.ui.main_window import MainWindow  # noqa: E402
from alliance_dir.ui.palette import SEMANTIC_BINDS, Palette  # noqa: E402
from alliance_dir.ui.table_model import DIFF_COLUMNS, DiffRow, DiffTableModel  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
THEME_QSS = PROJECT_ROOT / "src" / "alliance_dir" / "ui" / "theme.qss"
UI_DIR = PROJECT_ROOT / "src" / "alliance_dir" / "ui"

#: 每个可交互控件必须落地的状态选择器
SEVEN_STATE_SELECTORS: dict[str, tuple[str, ...]] = {
    "QPushButton": (
        "QPushButton:hover",
        "QPushButton:pressed",
        "QPushButton:focus",
        "QPushButton:disabled",
    ),
    "QToolButton": (
        "QToolButton:hover",
        "QToolButton:pressed",
        "QToolButton:focus",
        "QToolButton:disabled",
    ),
    "QLineEdit": ("QLineEdit:hover", "QLineEdit:focus", "QLineEdit:disabled"),
    "QComboBox": ("QComboBox:hover", "QComboBox:focus", "QComboBox:disabled"),
    "QCheckBox": ("QCheckBox:hover", "QCheckBox:focus", "QCheckBox:disabled"),
    "QTableView": ("QTableView:focus", "QTableView:disabled"),
    "QHeaderView": (
        "QHeaderView::section:hover",
        "QHeaderView::section:focus",
        "QHeaderView::section:disabled",
    ),
    "QTabBar": (
        "QTabBar::tab:hover",
        "QTabBar::tab:focus",
        "QTabBar::tab:disabled",
    ),
    "QMenu": (
        "QMenu::item:hover",
        "QMenu::item:focus",
        "QMenu::item:disabled",
    ),
    "QScrollBar": ("QScrollBar::handle:hover", "QScrollBar::handle:pressed"),
}

#: 三态容器（加载 / 空 / 错）
STATE_CONTAINERS: tuple[str, ...] = (
    'QFrame[state="loading"]',
    'QFrame[state="empty"]',
    'QFrame[state="error"]',
)

#: 令牌键的形态（界面代码里只允许出现这种形态的字符串）
TOKEN_NAME_RE = re.compile(r"^(?:color|font|space|radius|shadow|motion|layout)\.[a-z0-9.\-]+$")

HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\U00002B00-\U00002BFF]"
)
BARE_FONT_SIZE_RE = re.compile(r"font-size\s*[:=]\s*\d+px")

#: 本轮新增的界面模块（逐个扫裸色值 / emoji）
NEW_UI_MODULES: tuple[str, ...] = (
    "app.py",
    "delegate.py",
    "icons.py",
    "main_window.py",
    "palette.py",
    "states.py",
    "table_model.py",
    "trace_panel.py",
)


@pytest.fixture(scope="module")
def app() -> QApplication:
    application = QApplication.instance() or QApplication([])
    theme.apply_theme(application)
    return application


@pytest.fixture(scope="module")
def qss() -> str:
    return THEME_QSS.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def tokens() -> dict[str, str]:
    return theme.load_tokens()


# --------------------------------------------------------------------- 七态


@pytest.mark.parametrize("control", sorted(SEVEN_STATE_SELECTORS))
def test_interactive_control_has_base_style(control: str, qss: str) -> None:
    # 选择器可能成组写（"QCheckBox,\nQRadioButton {"），因此按「块选择器里出现过该控件」判定
    pattern = re.compile(r"([^{}]*\b" + re.escape(control) + r"\b[^{}]*)\{")
    assert pattern.search(qss), f"{control} 没有默认态"


@pytest.mark.parametrize("control", sorted(SEVEN_STATE_SELECTORS))
def test_interactive_control_has_seven_states(control: str, qss: str) -> None:
    missing = [
        selector
        for selector in SEVEN_STATE_SELECTORS[control]
        if selector not in qss
    ]
    assert not missing, f"{control} 缺状态：{missing}"


@pytest.mark.parametrize("container", STATE_CONTAINERS)
def test_state_container_present(container: str, qss: str) -> None:
    assert container in qss, f"缺 {container} 容器"


def test_states_module_declares_three_states() -> None:
    assert states.STATE_LOADING in states.STATES
    assert states.STATE_EMPTY in states.STATES
    assert states.STATE_ERROR in states.STATES
    assert states.STATE_READY in states.STATES


# ------------------------------------------------------------------- 文案


def test_empty_state_copy_is_complete() -> None:
    copy = states.EMPTY_COPY
    assert copy.title.strip(), "空态标题为空"
    assert copy.detail.strip(), "空态说明为空"
    assert copy.action.strip(), "空态没有下一步动作"


def test_error_state_copy_names_the_failed_layer() -> None:
    for layer in states.KNOWN_ERROR_LAYERS:
        copy = states.error_copy(layer)
        assert copy.title.strip(), "错态标题为空"
        assert copy.detail.strip(), "错态说明为空"
        assert copy.action.strip(), "错态没有下一步动作"
        assert layer in copy.title, f"错态标题没点名是哪一层：{copy.title}"
        assert layer in copy.detail, f"错态说明没点名是哪一层：{copy.detail}"


def test_loading_state_copy_is_complete() -> None:
    copy = states.LOADING_COPY
    assert copy.title.strip()
    assert copy.detail.strip()
    assert copy.action.strip()


# ------------------------------------------------------------------- 令牌


def test_all_semantic_colors_resolve(tokens: dict[str, str]) -> None:
    palette = Palette(tokens)
    for semantic in palette.semantic_names():
        assert palette.resolve(semantic).strip(), f"语义色 {semantic} 解析为空"


def test_palette_binds_only_existing_tokens(tokens: dict[str, str]) -> None:
    missing = sorted({name for name in SEMANTIC_BINDS.values() if name not in tokens})
    assert not missing, f"语义色绑定到不存在的令牌：{missing}"


def test_ui_modules_only_reference_existing_tokens(tokens: dict[str, str]) -> None:
    for module in NEW_UI_MODULES:
        text = (UI_DIR / module).read_text(encoding="utf-8")
        for name in re.findall(r"[\"']([a-z]+\.[a-z0-9.\-]+)[\"']", text):
            if not TOKEN_NAME_RE.match(name):
                continue
            assert name in tokens, f"{module} 引用了不存在的令牌：{name}"


@pytest.mark.parametrize("module", NEW_UI_MODULES)
def test_ui_modules_have_no_bare_color(module: str) -> None:
    text = (UI_DIR / module).read_text(encoding="utf-8")
    hits = HEX_RE.findall(text)
    assert not hits, f"{module} 出现裸色值：{hits}"


@pytest.mark.parametrize("module", NEW_UI_MODULES)
def test_ui_modules_have_no_bare_font_size(module: str) -> None:
    text = (UI_DIR / module).read_text(encoding="utf-8")
    hits = BARE_FONT_SIZE_RE.findall(text)
    assert not hits, f"{module} 出现裸字号：{hits}"


@pytest.mark.parametrize("module", NEW_UI_MODULES)
def test_ui_modules_use_no_emoji_as_icon(module: str) -> None:
    text = (UI_DIR / module).read_text(encoding="utf-8")
    hits = EMOJI_RE.findall(text)
    assert not hits, f"{module} 出现 emoji（多半在当图标用）：{hits}"


def test_qss_template_still_resolves_every_placeholder(tokens: dict[str, str]) -> None:
    rendered = theme.build_qss(tokens)
    assert "{{" not in rendered
    assert "QTableView" in rendered


# ------------------------------------------------------------------- 图标


def test_icons_are_inline_svg_not_emoji() -> None:
    assert icons.ICON_NAMES, "图标表是空的"
    svg = icons.render_svg("building", "#114E5B", 16)
    assert svg.startswith("<svg")
    assert "#114E5B" in svg
    assert "stroke-width" in svg


def test_object_type_icons_cover_three_types() -> None:
    assert set(icons.OBJECT_TYPE_ICONS) == {"org", "dept", "practitioner"}
    for name in icons.OBJECT_TYPE_ICONS.values():
        assert name in icons.ICON_BODIES


def test_every_layer_has_a_badge_style() -> None:
    from alliance_dir.validation.rules import Layer

    for layer in (Layer.STRUCTURE, Layer.DICTIONARY, Layer.BUSINESS, Layer.VERSION):
        assert layer in LAYER_STYLES, f"{layer} 没有徽标样式"


# ------------------------------------------------------------------- 模型


def test_table_model_has_seven_columns() -> None:
    from PySide6.QtCore import Qt

    model = DiffTableModel()
    assert model.columnCount() == 7
    assert len(DIFF_COLUMNS) == 7
    assert model.headerData(0, Qt.Horizontal) == "层级"
    assert model.headerData(6, Qt.Horizontal) == "建议动作"


def test_table_model_right_aligns_numeric_column_and_uses_tabular_font() -> None:
    from PySide6.QtCore import Qt

    model = DiffTableModel(
        [
            DiffRow(
                layer="结构层",
                object_type="org",
                code="H3301060001X",
                name="某机构",
                basis="医保发〔2019〕55号附件 第一条",
                raw_line=6,
                suggested_action="核对码位",
            )
        ]
    )
    index = model.index(0, 5)
    alignment = model.data(index, Qt.TextAlignmentRole)
    assert alignment & int(Qt.AlignRight), "报文行列没有右对齐"
    assert model.data(index, Qt.TextAlignmentRole) is not None

    from PySide6.QtGui import QFont

    font = model.data(model.index(0, 2), Qt.FontRole)
    assert isinstance(font, QFont), "编码列没有用等宽字体"


def test_table_model_exposes_roles_for_delegates() -> None:
    model = DiffTableModel(
        [
            DiffRow(
                layer="业务层",
                object_type="practitioner",
                code="D33010600001A",
                name="某医生",
                basis="医保发〔2019〕55号附件 第二条",
                raw_line=7,
                suggested_action="核对归属机构",
            )
        ]
    )
    index = model.index(0, 0)
    assert model.data(index, DiffTableModel.LayerRole) == "业务层"
    assert model.data(index, DiffTableModel.ObjectTypeRole) == "practitioner"
    assert model.data(index, DiffTableModel.RawLineRole) == 7


# ------------------------------------------------------------------- 主屏


def test_main_window_builds_with_expected_chrome(app: QApplication) -> None:
    window = MainWindow()
    assert window.table.model() is window.model
    assert window.model.columnCount() == 7
    assert len(window._metrics) == 3
    assert window.statusBar() is not None
    assert window.trace.step_count() == 0


def test_main_window_switches_between_states(app: QApplication) -> None:
    window = MainWindow()

    window.set_state(states.STATE_EMPTY)
    assert window.current_state() == states.STATE_EMPTY
    assert window.empty_panel().title().strip()

    window.set_state(states.STATE_LOADING)
    assert window.current_state() == states.STATE_LOADING

    window.set_state(states.STATE_ERROR, layer="官方编码字典")
    assert window.current_state() == states.STATE_ERROR
    assert "官方编码字典" in window.error_panel().title()

    window.set_state(states.STATE_READY)
    assert window.current_state() == states.STATE_READY


def test_main_window_renders_a_real_pixmap(app: QApplication) -> None:
    """离屏真渲染：骨架必须画得出东西，不能只过构造。"""
    window = MainWindow()
    window.resize(1280, 800)
    window.show()
    app.processEvents()
    pixmap = window.grab()
    assert not pixmap.isNull()
    assert pixmap.width() == 1280
    image = pixmap.toImage()
    assert image.pixelColor(5, 5).name() != image.pixelColor(640, 400).name(), (
        "整屏只有一个颜色，说明没有画出内容"
    )
    window.close()


def test_trace_panel_renders_steps(app: QApplication) -> None:
    window = MainWindow()
    window.set_steps(
        [
            {"index": 1, "tool": "取本院目录", "elapsed": "1.2s"},
            {"index": 2, "tool": "取区域目录", "elapsed": "0.9s"},
            {"index": 3, "tool": "结构层校验", "elapsed": "0.1s", "error": "TIMEOUT"},
        ]
    )
    texts = window.trace.step_texts()
    assert len(texts) == 3
    assert "取本院目录" in texts[0]
    assert "TIMEOUT" in texts[2], "失败步被藏起来了"
    window.close()
