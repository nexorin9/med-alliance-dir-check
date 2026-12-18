"""差异表自绘代理：判定层徽标、对象类型图标、报文行链接。

三件事都用自绘画，不靠浏览器式的标签控件：

* **判定层徽标** —— 色 + 文字双编码（色盲用户靠文字也能分辨层）；
* **对象类型图标** —— 机构 / 科室 / 人员各一个内嵌 SVG，**不用 emoji**；
* **报文行链接** —— 显示成 ``导出件#L6``，点得回原文。

颜色一律来自令牌（见 :mod:`alliance_dir.ui.palette`），代码里不出现裸色值。
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

from . import icons, theme
from .palette import Palette
from .table_model import COLUMN_INDEX, DiffTableModel

__all__ = [
    "LAYER_STYLES",
    "LAYER_SHORT_LABELS",
    "LayerBadgeDelegate",
    "ObjectTypeIconDelegate",
    "RawLineDelegate",
]


#: 判定层 → (底色语义名, 字色语义名, 描边语义名)
LAYER_STYLES: dict[str, tuple[str, str, str]] = {
    "结构层": ("layer_structure_bg", "layer_structure_fg", "layer_structure_border"),
    "字典层": ("layer_dictionary_bg", "layer_dictionary_fg", "layer_dictionary_border"),
    "业务层": ("layer_business_bg", "layer_business_fg", "layer_business_border"),
    "版本层": ("layer_version_bg", "layer_version_fg", "layer_version_border"),
}

#: 判定层 → 徽标上的短标签（宽度有限，色 + 文字双编码）
LAYER_SHORT_LABELS: dict[str, str] = {
    "结构层": "结构",
    "字典层": "字典",
    "业务层": "业务",
    "版本层": "版本",
}

#: 对象类型 → 界面上的中文说法
OBJECT_TYPE_LABELS: dict[str, str] = {
    "org": "机构",
    "dept": "科室",
    "practitioner": "人员",
}


class _BaseDelegate(QStyledItemDelegate):
    """自绘代理的公共部分：底板交给样式，内容自己画。"""

    def __init__(self, palette: Palette | None = None, parent: Any = None) -> None:
        super().__init__(parent)
        self._palette = palette or Palette()

    def _paint_base(self, painter: QPainter, option: Any, opt: QStyleOptionViewItem) -> None:
        """画行底板（选中 / 悬停 / 斑马纹由样式表负责），不画文字。"""
        opt.text = ""
        widget = option.widget
        style = widget.style() if widget is not None else None
        if style is not None:
            style.drawControl(QStyle.CE_ItemViewItem, opt, painter, widget)


class LayerBadgeDelegate(_BaseDelegate):
    """把「层级」列画成一枚圆角徽标。"""

    def __init__(self, palette: Palette | None = None, parent: Any = None) -> None:
        super().__init__(palette, parent)
        self._font = theme.ui_font(size="font.text-xs", weight="font.weight-medium")
        self._padding = theme.px("space.2")
        self._radius = theme.px("radius.pill")

    def paint(self, painter: QPainter, option: Any, index: Any) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        layer = index.data(DiffTableModel.LayerRole) or ""
        style = LAYER_STYLES.get(layer)
        if style is None:
            super().paint(painter, option, index)
            return

        bg_name, fg_name, border_name = style
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        self._paint_base(painter, option, opt)

        selected = bool(opt.state & QStyle.State_Selected)
        background = self._palette.resolve("selected" if selected else bg_name)
        rect = opt.rect.adjusted(self._padding, 0, -self._padding, 0)
        painter.setBrush(QColor(background))
        painter.setPen(QPen(QColor(self._palette.resolve(border_name)), 1))
        painter.drawRoundedRect(rect, self._radius, self._radius)

        label = LAYER_SHORT_LABELS.get(layer, layer)
        painter.setFont(self._font)
        painter.setPen(QColor(self._palette.resolve(fg_name)))
        painter.drawText(rect, Qt.AlignCenter, label)
        painter.restore()


class ObjectTypeIconDelegate(_BaseDelegate):
    """把「对象类型」列画成图标 + 中文说法。"""

    def __init__(self, palette: Palette | None = None, parent: Any = None) -> None:
        super().__init__(palette, parent)
        self._font = theme.ui_font(size="font.text-sm")
        self._gap = theme.px("space.1")
        self._icon_size = theme.px("font.text-base")

    def paint(self, painter: QPainter, option: Any, index: Any) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        object_type = index.data(DiffTableModel.ObjectTypeRole) or ""
        icon_name = icons.OBJECT_TYPE_ICONS.get(object_type)
        if icon_name is None:
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        self._paint_base(painter, option, opt)

        selected = bool(opt.state & QStyle.State_Selected)
        color = self._palette.resolve("primary" if selected else "text_secondary")
        icon_rect = opt.rect.adjusted(self._gap, 0, 0, 0)
        size = QSize(self._icon_size, self._icon_size)
        top = opt.rect.y() + (opt.rect.height() - self._icon_size) // 2
        icon_rect.setTop(top)
        icon_rect.setHeight(self._icon_size)
        icon_rect.setWidth(self._icon_size)
        painter.drawPixmap(icon_rect, icons.icon(icon_name, color, self._icon_size).pixmap(size))

        text_rect = opt.rect.adjusted(self._icon_size + self._gap * 2, 0, 0, 0)
        label = OBJECT_TYPE_LABELS.get(object_type, object_type)
        painter.setFont(self._font)
        painter.setPen(QColor(color))
        metrics = QFontMetrics(self._font)
        painter.drawText(
            text_rect,
            int(Qt.AlignLeft | Qt.AlignVCenter),
            metrics.elidedText(label, Qt.ElideRight, text_rect.width()),
        )
        painter.restore()


class RawLineDelegate(_BaseDelegate):
    """把「报文行」列画成可回指原文的链接样式。"""

    def __init__(self, palette: Palette | None = None, parent: Any = None) -> None:
        super().__init__(palette, parent)
        self._font = theme.ui_font(size="font.text-sm", family="font.mono")
        self._padding = theme.px("space.2")

    def paint(self, painter: QPainter, option: Any, index: Any) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        raw_line = index.data(DiffTableModel.RawLineRole)
        if raw_line is None:
            super().paint(painter, option, index)
            return

        painter.save()
        self._paint_base(painter, option, opt)

        selected = bool(opt.state & QStyle.State_Selected)
        color = self._palette.resolve("primary" if selected else "text_secondary")
        painter.setFont(self._font)
        painter.setPen(QColor(color))
        text = f"导出件#L{raw_line}"
        rect = opt.rect.adjusted(self._padding, 0, -self._padding, 0)
        painter.drawText(rect, int(Qt.AlignRight | Qt.AlignVCenter), text)
        painter.restore()


def install_delegates(
    table: Any,
    column: str,
    delegate: QStyledItemDelegate,
) -> None:
    """把代理装到指定列上（按列名定位，列序变了也不会装错）。"""
    idx = COLUMN_INDEX.get(column)
    if idx is None:
        raise KeyError(f"差异表没有这一列：{column}")
    table.setItemDelegateForColumn(idx, delegate)
