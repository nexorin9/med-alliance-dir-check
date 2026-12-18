"""内嵌 SVG 图标（描边风格，24×24 视图框）。

规矩：

* **不用 emoji 当图标** —— emoji 是「像 demo」的最强信号；
* **不用 PNG 缩放** —— 图标是矢量，缩放不糊；
* **颜色不写死** —— 描边色在渲染时由令牌注入（``{{fg}}`` 占位）。

图标路径表来自通用描边图标集（building / network / user 等），随项目内联，
不联网取、不依赖第三方图标字体。院内机器常年不出内网，图标必须自给。
"""

from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

__all__ = [
    "ICON_BODIES",
    "ICON_NAMES",
    "OBJECT_TYPE_ICONS",
    "render_svg",
    "icon",
]


#: 图标名 → SVG 内部路径（24×24 视图框，描边风格）
ICON_BODIES: dict[str, str] = {
    "building": (
        '<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18"/>'
        '<path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/>'
        '<path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2"/>'
        '<path d="M10 6h4"/><path d="M10 10h4"/><path d="M10 14h4"/><path d="M10 18h4"/>'
    ),
    "network": (
        '<rect x="16" y="16" width="6" height="6" rx="1"/>'
        '<rect x="2" y="16" width="6" height="6" rx="1"/>'
        '<rect x="9" y="2" width="6" height="6" rx="1"/>'
        '<path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"/>'
        '<path d="M12 12V8"/>'
    ),
    "user": (
        '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/>'
        '<circle cx="12" cy="7" r="4"/>'
    ),
    "file-text": (
        '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>'
        '<path d="M14 2v5h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>'
    ),
    "hash": '<path d="M4 9h16"/><path d="M4 15h16"/><path d="M10 3 8 21"/><path d="M16 3l-2 18"/>',
    "refresh": (
        '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/>'
        '<path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/>'
        '<path d="M8 16H3v5"/>'
    ),
    "download": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>'
    ),
    "inbox": (
        '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/>'
        '<path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>'
    ),
    "alert-triangle": (
        '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/>'
        '<path d="M12 9v4"/><path d="M12 17h.01"/>'
    ),
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "x": '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    "layers": (
        '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/>'
        '<path d="m22 12.18-9.17 4.16a2 2 0 0 1-1.66 0L2 12.18"/>'
        '<path d="m22 17.18-9.17 4.16a2 2 0 0 1-1.66 0L2 17.18"/>'
    ),
    "list": '<path d="M8 6h13"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M3 6h.01"/><path d="M3 12h.01"/><path d="M3 18h.01"/>',
}

#: 全部图标名
ICON_NAMES: tuple[str, ...] = tuple(sorted(ICON_BODIES))

#: 目录对象类型 → 图标名（机构 / 科室 / 人员）
OBJECT_TYPE_ICONS: dict[str, str] = {
    "org": "building",
    "dept": "network",
    "practitioner": "user",
}

_SVG_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
    'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
)


def render_svg(name: str, color: str, size: int) -> str:
    """把图标渲染成 SVG 文本（描边色由调用方从令牌取）。

    :param name: 图标名，取自 :data:`ICON_BODIES`
    :param color: 描边色，必须来自令牌（不要在调用处写死色值）
    :param size: 画布边长（像素），调用方从令牌换算
    """
    try:
        body = ICON_BODIES[name]
    except KeyError as exc:
        raise KeyError(f"图标不存在：{name}") from exc
    return _SVG_TEMPLATE.format(size=size, color=color, body=body)


def icon(name: str, color: str, size: int) -> QIcon:
    """渲染图标为 ``QIcon``（离屏渲染矢量，不落 PNG 文件）。"""
    renderer = QSvgRenderer(QByteArray(render_svg(name, color, size).encode("utf-8")))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)
