"""桌面外壳入口：起应用、装主题、开主窗口。

日常入口是 ``python -m alliance_dir.app``；``python -m alliance_dir.cli``
是运维排障通道（doctor / run-once），两者互不干扰。

主题在窗口出现之前就装好 —— 裸 ``QApplication`` 默认样式是「像半成品」的
最大来源，装不上令牌直接失败，不静默降级。
"""

from __future__ import annotations

import sys
from typing import Any, Sequence

from . import theme
from .main_window import MainWindow
from .palette import Palette

__all__ = ["build_application", "build_main_window", "main"]


def build_application(argv: Sequence[str] | None = None) -> Any:
    """起（或复用）``QApplication`` 并装上令牌主题。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication(list(argv) if argv is not None else sys.argv)
    theme.apply_theme(app)
    return app


def build_main_window(palette: Palette | None = None) -> MainWindow:
    """造主窗口（不显示）。"""
    return MainWindow(palette=palette or Palette())


def main(argv: Sequence[str] | None = None) -> int:
    """开窗口并进入事件循环。"""
    app = build_application(argv)
    window = build_main_window()
    window.show()
    return int(app.exec())


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
