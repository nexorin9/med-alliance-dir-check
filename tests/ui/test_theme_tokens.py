"""主题层自检：令牌 ↔ QSS 模板 ↔ tokens.css 三者必须对齐。

守的是四条硬约束：

1. 令牌真源可加载，且分组齐全；
2. QSS 模板里的每个占位符都能在令牌表里找到（找不到必须构建失败，不许静默退化）；
3. QSS 里没有裸色值 / 裸字号，颜色与尺寸一律走令牌；
4. 交互控件的焦点态、加载 / 空 / 错三态都在模板里有落点。
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alliance_dir.ui import theme  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TOKENS_JSON = PROJECT_ROOT / "design-system" / "tokens.json"
TOKENS_CSS = PROJECT_ROOT / "design-system" / "tokens.css"
THEME_QSS = PROJECT_ROOT / "src" / "alliance_dir" / "ui" / "theme.qss"

HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
PLACEHOLDER_RE = re.compile(r"\{\{([a-z0-9.\-]+)\}\}")
CONTROL_RE = re.compile(r"^\s*(Q[A-Za-z]+)", re.MULTILINE)

#: UI_BASELINE.md 规定的语义四色，值不能漂
BASELINE_SEMANTIC = {
    "color.success": "#067647",
    "color.warning": "#B54708",
    "color.danger": "#B42318",
    "color.info": "#175CD3",
}

#: UI_BASELINE.md 规定的动效四档
BASELINE_DURATIONS = {
    "motion.dur-1": 120,
    "motion.dur-2": 180,
    "motion.dur-3": 240,
    "motion.dur-4": 320,
}


@pytest.fixture(scope="module")
def tokens() -> dict[str, str]:
    return theme.load_tokens()


@pytest.fixture(scope="module")
def qss_template() -> str:
    return THEME_QSS.read_text(encoding="utf-8")


def test_tokens_load_with_all_groups(tokens: dict[str, str]) -> None:
    assert len(tokens) >= 100, f"令牌数量偏少：{len(tokens)}"
    for group in ("color", "font", "space", "radius", "shadow", "motion", "layout"):
        assert any(name.startswith(f"{group}.") for name in tokens), f"缺分组：{group}"


def test_semantic_colors_match_baseline(tokens: dict[str, str]) -> None:
    for name, expected in BASELINE_SEMANTIC.items():
        assert tokens[name] == expected, f"{name} 漂移：{tokens[name]} != {expected}"


def test_motion_durations_match_baseline(tokens: dict[str, str]) -> None:
    for name, expected in BASELINE_DURATIONS.items():
        assert theme.duration_ms(name, tokens) == expected


def test_template_placeholders_all_resolve(tokens: dict[str, str], qss_template: str) -> None:
    names = set(PLACEHOLDER_RE.findall(qss_template))
    assert names, "模板里一个占位符都没有，主题不可能生效"
    missing = sorted(names - set(tokens))
    assert not missing, f"模板引用了令牌表里没有的键：{missing}"


def test_build_qss_leaves_no_placeholder(tokens: dict[str, str]) -> None:
    rendered = theme.build_qss(tokens)
    assert "{{" not in rendered, "渲染后仍有未替换的占位符"
    assert len(rendered) > 3000, "渲染出的样式表过短，控件覆盖可能没写全"


def test_build_qss_fails_loudly_on_missing_token(tokens: dict[str, str]) -> None:
    broken = {k: v for k, v in tokens.items() if k != "color.primary"}
    with pytest.raises(theme.TokenError):
        theme.build_qss(broken)


def test_theme_qss_has_no_bare_color(qss_template: str) -> None:
    # 模板里只允许占位符；真实色值只应出现在 tokens.json / tokens.css
    assert not HEX_RE.search(qss_template), "theme.qss 出现了裸色值"


def test_theme_qss_has_no_bare_font_size(qss_template: str) -> None:
    bare = re.findall(r"font-size\s*:\s*\d+px", qss_template)
    assert not bare, f"theme.qss 出现了裸字号：{bare}"


def test_theme_qss_covers_at_least_14_controls(qss_template: str) -> None:
    controls = {name for name in CONTROL_RE.findall(qss_template)}
    assert len(controls) >= 14, f"控件覆盖不足：{sorted(controls)}（{len(controls)} 个）"


@pytest.mark.parametrize(
    "control",
    [
        "QPushButton",
        "QLineEdit",
        "QComboBox",
        "QCheckBox",
        "QToolButton",
        "QTableView",
        "QHeaderView",
        "QGroupBox",
        "QTabWidget",
        "QStatusBar",
        "QToolTip",
        "QScrollBar",
        "QMenu",
        "QDialog",
        "QProgressBar",
    ],
)
def test_theme_qss_covers_required_controls(qss_template: str, control: str) -> None:
    assert control in qss_template, f"theme.qss 未覆盖 {control}"


@pytest.mark.parametrize(
    "selector",
    [
        "QPushButton:focus",
        "QLineEdit:focus",
        "QComboBox:focus",
        "QCheckBox:focus",
        "QToolButton:focus",
        "QTableView:focus",
        "QTabBar::tab:focus",
    ],
)
def test_interactive_controls_have_focus_style(qss_template: str, selector: str) -> None:
    assert selector in qss_template, f"{selector} 缺焦点可见态"


@pytest.mark.parametrize(
    "state", ["loading", "empty", "error", "warning", "info", "success"]
)
def test_three_states_have_container(qss_template: str, state: str) -> None:
    assert f'QFrame[state="{state}"]' in qss_template, f"缺 {state} 态容器"


def test_tokens_css_mirrors_tokens_json(tokens: dict[str, str]) -> None:
    css = TOKENS_CSS.read_text(encoding="utf-8")
    declared = set(re.findall(r"(--[a-z0-9\-]+)\s*:", css))
    expected = {f"--{name.replace('.', '-')}" for name in tokens}
    missing = sorted(expected - declared)
    assert not missing, f"tokens.css 少了这些令牌：{missing}"


def test_tokens_css_has_reduced_motion_fallback() -> None:
    css = TOKENS_CSS.read_text(encoding="utf-8")
    assert "prefers-reduced-motion" in css, "tokens.css 缺动效降级块"


def test_tokens_json_is_valid_json_with_values() -> None:
    raw = json.loads(TOKENS_JSON.read_text(encoding="utf-8"))
    assert "$description" in raw
    for group in ("color", "font", "space", "radius", "shadow", "motion", "layout"):
        for name, node in raw[group].items():
            assert "$value" in node, f"{group}.{name} 缺 $value"


def test_apply_theme_to_qapplication() -> None:
    """主题能真正装到 Qt 上（离屏），说明 QSS 没有解析错误。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    sheet = theme.apply_theme(app)
    assert sheet and "QTableView" in sheet
