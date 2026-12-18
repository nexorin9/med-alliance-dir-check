"""界面语义色板：把令牌名绑成界面代码里用的语义名。

界面代码只说「这行是危险色」「这是主色」，不直接写色值。语义名 → 令牌名的
绑定表在本文件里，颜色真值仍然只有 ``design-system/tokens.json`` 一处。

绑定表里出现令牌表没有的键时直接抛 :class:`theme.TokenError` —— 宁可构建
失败，也不要界面悄悄退回 Qt 默认色。
"""

from __future__ import annotations

from typing import Any, Iterable

from . import theme

__all__ = ["SEMANTIC_BINDS", "Palette"]


#: 语义名 → 令牌名。语义名按「用途」命名，不按颜色命名。
SEMANTIC_BINDS: dict[str, str] = {
    "page": "color.bg-page",
    "surface": "color.bg-surface",
    "sunken": "color.bg-sunken",
    "hover": "color.bg-hover",
    "selected": "color.bg-selected",
    "disabled_bg": "color.bg-disabled",
    "border": "color.border",
    "border_strong": "color.border-strong",
    "text_primary": "color.text-primary",
    "text_secondary": "color.text-secondary",
    "text_placeholder": "color.text-placeholder",
    "text_disabled": "color.text-disabled",
    "text_inverse": "color.text-inverse",
    "primary": "color.primary",
    "primary_subtle": "color.primary-subtle",
    "on_primary": "color.on-primary",
    "ring": "color.ring",
    "success": "color.success",
    "success_subtle": "color.success-subtle",
    "success_border": "color.success-border",
    "warning": "color.warning",
    "warning_subtle": "color.warning-subtle",
    "warning_border": "color.warning-border",
    "danger": "color.danger",
    "danger_subtle": "color.danger-subtle",
    "danger_border": "color.danger-border",
    "info": "color.info",
    "info_subtle": "color.info-subtle",
    "info_border": "color.info-border",
    "layer_structure_bg": "color.layer-structure-bg",
    "layer_structure_fg": "color.layer-structure-fg",
    "layer_structure_border": "color.layer-structure-border",
    "layer_dictionary_bg": "color.layer-dictionary-bg",
    "layer_dictionary_fg": "color.layer-dictionary-fg",
    "layer_dictionary_border": "color.layer-dictionary-border",
    "layer_business_bg": "color.layer-business-bg",
    "layer_business_fg": "color.layer-business-fg",
    "layer_business_border": "color.layer-business-border",
    "layer_version_bg": "color.layer-version-bg",
    "layer_version_fg": "color.layer-version-fg",
    "layer_version_border": "color.layer-version-border",
}


class Palette:
    """语义色板：语义名 → 真实色值。

    实例化时做一次全量校验（绑定表里每个令牌都必须存在），之后取色走缓存。
    """

    def __init__(self, tokens: dict[str, str] | None = None) -> None:
        self._tokens: dict[str, str] = dict(theme.load_tokens() if tokens is None else tokens)
        missing = sorted(
            token_name
            for token_name in SEMANTIC_BINDS.values()
            if token_name not in self._tokens
        )
        if missing:
            raise theme.TokenError("令牌表缺少这些语义色：" + "、".join(missing))
        self._cache: dict[str, str] = {}

    def __getitem__(self, name: str) -> str:
        return self.resolve(name)

    def resolve(self, name: str) -> str:
        """取语义色的真实色值（``#RRGGBB`` 或 ``rgba(...)``）。"""
        if name not in self._cache:
            try:
                token_name = SEMANTIC_BINDS[name]
            except KeyError as exc:
                raise theme.TokenError(f"未知语义色：{name}") from exc
            self._cache[name] = self._tokens[token_name]
        return self._cache[name]

    def qcolor(self, name: str) -> Any:
        """取语义色对应的 ``QColor``（供自绘用）。"""
        from PySide6.QtGui import QColor

        return QColor(self.resolve(name))

    def token_names(self) -> Iterable[str]:
        """列出本色板引用的全部令牌名（供自检核对）。"""
        return sorted(set(SEMANTIC_BINDS.values()))

    def semantic_names(self) -> Iterable[str]:
        """列出全部语义名。"""
        return sorted(SEMANTIC_BINDS)
