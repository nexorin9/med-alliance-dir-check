"""Qt 主题装载：令牌真源 → QSS。

设计令牌的唯一真源是 ``design-system/tokens.json``。``theme.qss`` 是**模板**，
里面的 ``{{令牌名}}`` 由本模块注入真实值 —— QSS 不支持 CSS 变量，这是 Qt 端
令牌先行的标准做法（见 ``uis/UI_BASELINE.md`` §八）。

本模块只做三件事：

1. 读令牌（:func:`load_tokens`）
2. 注入模板得到最终 QSS（:func:`build_qss`）
3. 把令牌翻译成 Qt 侧的可用值（字号、动画时长、等宽数字字体）

改外观一律回 ``tokens.json``；不要在 ``theme.qss`` 里写裸色值、裸字号、裸间距。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

__all__ = [
    "PROJECT_ROOT",
    "TOKENS_PATH",
    "TEMPLATE_PATH",
    "TokenError",
    "load_tokens",
    "build_qss",
    "apply_theme",
    "token",
    "duration_ms",
    "ui_font",
    "tabular_font",
    "set_property",
]

#: 项目根（src/alliance_dir/ui/theme.py → 上溯三级）
PROJECT_ROOT = Path(__file__).resolve().parents[3]
#: 令牌真源
TOKENS_PATH = PROJECT_ROOT / "design-system" / "tokens.json"
#: QSS 模板
TEMPLATE_PATH = Path(__file__).resolve().parent / "theme.qss"

_PLACEHOLDER_RE = re.compile(r"\{\{([a-z0-9.\-]+)\}\}")
_DIMENSION_RE = re.compile(r"^(-?[\d.]+)px$")
_DURATION_RE = re.compile(r"^(\d+)ms$")

#: CSS 通用族在 Qt 里不是真实字体名，剔掉免得 Qt 当成不存在的字体去匹配
_CSS_GENERIC_FAMILIES = {
    "-apple-system",
    "blinkmacsystemfont",
    "system-ui",
    "sans-serif",
    "serif",
    "monospace",
    "ui-monospace",
}

#: 令牌分组顺序保持与 tokens.json 一致，便于 docs/DESIGN.md 与代码对照
_SECTIONS = ("color", "font", "space", "radius", "shadow", "motion", "layout")


class TokenError(RuntimeError):
    """令牌缺失或格式不对。"""


def _flatten(node: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """把 tokens.json 的分组结构摊平成 ``分组.名称 -> 值``。

    ``meta`` 分组与 ``$`` 前缀键（``$schema`` / ``$description``）是元信息，
    不是设计令牌，不进令牌表。
    """
    flat: dict[str, str] = {}
    for key, value in node.items():
        if key == "meta" or key.startswith("$"):
            continue
        path = f"{prefix}{key}"
        if isinstance(value, dict) and "$value" in value:
            flat[path] = str(value["$value"])
        elif isinstance(value, dict):
            flat.update(_flatten(value, f"{path}."))
        else:
            flat[path] = str(value)
    return flat


def load_tokens(path: Path | str | None = None) -> dict[str, str]:
    """读取令牌并摊平成 ``分组.名称 -> 值`` 的扁平字典。

    读到的键形如 ``color.primary``、``font.text-base``、``motion.dur-1``。
    """
    target = Path(path) if path is not None else TOKENS_PATH
    if not target.is_file():
        raise TokenError(f"令牌文件不存在：{target}")
    with target.open(encoding="utf-8") as fh:
        raw = json.load(fh)
    flat = _flatten(raw)
    if not flat:
        raise TokenError(f"令牌文件为空：{target}")
    return flat


def build_qss(
    tokens: dict[str, str] | None = None,
    template_path: Path | str | None = None,
) -> str:
    """把 QSS 模板里的 ``{{令牌名}}`` 注入成真实值。

    模板里出现令牌表以外的键会直接抛 :class:`TokenError` —— 宁可构建失败，
    也不要让界面悄悄退回默认样式。
    """
    table = tokens if tokens is not None else load_tokens()
    template_file = Path(template_path) if template_path is not None else TEMPLATE_PATH
    if not template_file.is_file():
        raise TokenError(f"QSS 模板不存在：{template_file}")
    template = template_file.read_text(encoding="utf-8")

    missing: list[str] = []

    def _sub(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in table:
            missing.append(name)
            return match.group(0)
        return table[name]

    rendered = _PLACEHOLDER_RE.sub(_sub, template)
    if missing:
        raise TokenError(
            "QSS 模板引用了令牌表里没有的键："
            + "、".join(sorted(set(missing)))
        )
    return rendered


def apply_theme(app: Any, tokens: dict[str, str] | None = None) -> str:
    """把渲染后的 QSS 装到 ``QApplication`` 上，返回最终样式表文本。"""
    sheet = build_qss(tokens)
    app.setStyleSheet(sheet)
    return sheet


def token(name: str, tokens: dict[str, str] | None = None) -> str:
    """取单个令牌值；``name`` 形如 ``color.primary``。"""
    table = tokens if tokens is not None else load_tokens()
    try:
        return table[name]
    except KeyError as exc:
        raise TokenError(f"令牌不存在：{name}") from exc


def duration_ms(name: str, tokens: dict[str, str] | None = None) -> int:
    """把动效时长令牌换算成毫秒整数，供 ``QPropertyAnimation`` 使用。

    ``motion.dur-1`` → ``120``。QSS 没有 transition 语法，动画时长一律从这里取。
    """
    raw = token(name, tokens)
    match = _DURATION_RE.match(raw.strip())
    if not match:
        raise TokenError(f"动效令牌不是毫秒值：{name} = {raw}")
    return int(match.group(1))


def px(name: str, tokens: dict[str, str] | None = None) -> int:
    """把间距 / 圆角 / 尺寸类令牌换算成像素整数。"""
    raw = token(name, tokens)
    match = _DIMENSION_RE.match(raw.strip())
    if not match:
        raise TokenError(f"尺寸令牌不是像素值：{name} = {raw}")
    return int(round(float(match.group(1))))


def _qt_families(font_stack: str) -> list[str]:
    """把 CSS 字体栈翻译成 Qt 认得的字体族列表。"""
    families: list[str] = []
    for part in font_stack.split(","):
        name = part.strip().strip("\"'")
        if not name or name.lower() in _CSS_GENERIC_FAMILIES:
            continue
        families.append(name)
    return families


def ui_font(
    size: str = "font.text-base",
    weight: str = "font.weight-regular",
    family: str = "font.sans",
    tokens: dict[str, str] | None = None,
) -> Any:
    """按令牌构造字体（家族 / 字号 / 字重）。

    字体族、字号、字重全部来自令牌，代码里不写裸字号。
    """
    from PySide6.QtGui import QFont

    table = tokens if tokens is not None else load_tokens()
    font = QFont()
    font.setFamilies(_qt_families(table[family]))
    font.setPixelSize(px(size, table))
    font.setWeight(QFont.Weight(int(table[weight])))
    return font


def tabular_font(
    size: str = "font.text-sm",
    weight: str = "font.weight-regular",
    tokens: dict[str, str] | None = None,
) -> Any:
    """构造开了等宽数字（tabular）的字体。

    编码、序号、金额、比率列必须用等宽数字，否则换行时会跳字。
    Qt 侧对应 Web 的 ``tabular-nums``：``QFont.StyleHint.TabularNumbers``（Qt 6.7+）。
    """
    from PySide6.QtGui import QFont

    table = tokens if tokens is not None else load_tokens()
    font = ui_font(size=size, weight=weight, tokens=table)
    tabular = getattr(QFont, "StyleHint", None)
    if tabular is not None and hasattr(tabular, "TabularNumbers"):
        font.setStyleHint(tabular.TabularNumbers)
    return font


def set_property(widget: Any, name: str, value: str) -> None:
    """设置 QSS 动态属性并让样式重新生效。

    QSS 的 ``[variant="primary"]`` 之类选择器依赖动态属性，改完必须
    unpolish + polish 一次，否则界面不会跟着变。
    """
    widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def token_names(tokens: dict[str, str] | None = None) -> Iterable[str]:
    """按分组顺序列出全部令牌名（供文档与自检使用）。"""
    table = tokens if tokens is not None else load_tokens()
    seen: list[str] = []
    for section in _SECTIONS:
        prefix = f"{section}."
        for name in table:
            if name.startswith(prefix):
                seen.append(name)
    for name in table:
        if name not in seen:
            seen.append(name)
    return seen
