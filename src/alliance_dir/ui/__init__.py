"""桌面界面层。

本包只负责呈现与交互，不直接写业务状态（台账写入走 workflow 层）。

模块分工：

* :mod:`alliance_dir.ui.theme` —— 令牌真源 → QSS（外观改这里，不改代码）
* :mod:`alliance_dir.ui.palette` —— 语义色名 → 令牌名（界面代码里的颜色入口）
* :mod:`alliance_dir.ui.icons` —— 内嵌 SVG 图标（不用 emoji、不用 PNG）
* :mod:`alliance_dir.ui.table_model` —— 差异表只读模型（七列固定）
* :mod:`alliance_dir.ui.delegate` —— 判定层徽标 / 对象类型图标 / 报文行链接
* :mod:`alliance_dir.ui.states` —— 加载 / 空 / 错三态文案
* :mod:`alliance_dir.ui.trace_panel` —— 右侧步骤轨迹栏
* :mod:`alliance_dir.ui.main_window` —— 主屏骨架
* :mod:`alliance_dir.ui.app` —— 桌面入口
"""

from __future__ import annotations

__all__ = [
    "app",
    "delegate",
    "icons",
    "ledger_view",
    "main_window",
    "palette",
    "states",
    "table_model",
    "table_query",
    "theme",
    "trace_panel",
    "tray",
]
