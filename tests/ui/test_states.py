"""Task 42：三态文案 / 四类错误 / 动效处数 ≤ 3 / QSS 无裸色值。"""

from __future__ import annotations

import re
from pathlib import Path

from alliance_dir.ui import states, theme

PROJECT_ROOT = Path(__file__).resolve().parents[2]
QSS = PROJECT_ROOT / "src" / "alliance_dir" / "ui" / "theme.qss"

HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
BARE_FONT_SIZE_RE = re.compile(r"font-size\s*:\s*\d+px", re.I)


def test_three_states_have_complete_copy() -> None:
    for copy in (
        states.LOADING_COPY,
        states.EMPTY_COPY,
        states.error_copy("官方编码字典"),
    ):
        assert copy.title.strip()
        assert copy.detail.strip()
        assert copy.action.strip()
    assert set(states.STATES) == {"ready", "loading", "empty", "error"}


def test_loading_copy_names_the_layer() -> None:
    copy = states.loading_copy("区域目录")
    assert "区域目录" in copy.title
    assert "区域目录" in copy.detail
    assert copy.action.strip()


def test_four_error_categories_are_separate() -> None:
    assert set(states.ERROR_CATEGORIES) == {"取数失败", "字典失败", "模型失败", "提交失败"}
    for kind in states.ERROR_CATEGORIES:
        copy = states.error_copy_for(kind)
        assert kind in copy.title
        assert copy.detail.strip()
        assert len(copy.action.strip()) >= 10, f"{kind} 没给处理建议"


def test_animation_slots_at_most_three_and_downgrade_works() -> None:
    assert len(states.ANIMATION_SLOTS) <= 3
    assert states.max_animations() <= 3
    assert set(states.ANIMATION_TOKENS) == set(states.ANIMATION_SLOTS)

    tokens = theme.load_tokens()
    assert all(name in tokens for name in states.ANIMATION_TOKENS.values())
    before = states.animations_enabled()
    try:
        states.set_animations_enabled(True)
        assert states.animation_duration("面板进出 240ms", tokens) == 240
        assert states.animation_duration("轨迹步进 320ms", tokens) == 320
        states.set_animations_enabled(False)
        for slot in states.ANIMATION_SLOTS:
            assert states.animation_duration(slot, tokens) == 0
    finally:
        states.set_animations_enabled(before)


def test_theme_qss_has_no_bare_color_or_font_size() -> None:
    text = re.sub(r"/\*.*?\*/", "", QSS.read_text(encoding="utf-8"), flags=re.S)
    assert "{{" in text, "QSS 应该是模板，不该写死令牌值"
    assert not HEX_RE.findall(text), "QSS 出现裸色值"
    assert not BARE_FONT_SIZE_RE.findall(text), "QSS 出现裸字号"
