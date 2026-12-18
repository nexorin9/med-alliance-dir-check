"""托盘常驻与日/周调度（Task 41）：托盘菜单 + ETag 304 跳过重算 + 失败隔离。

托盘菜单「立即核查 / 导出整改单 / 退出」；到点拉目录；ETag 304 时跳过重算
并提示「目录未变」；调度失败写日志并提示，不阻塞主进程、不静默退出。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

__all__ = ["Schedule", "TrayActions", "Scheduler", "TRAY_MENU"]

logger = logging.getLogger(__name__)

TRAY_MENU = ("立即核查", "导出整改单", "退出")


class Schedule(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"


class TrayActions(str, Enum):
    """托盘菜单项，与 :data:`TRAY_MENU` 一一对应。"""

    CHECK_NOW = "立即核查"
    EXPORT = "导出整改单"
    QUIT = "退出"


@dataclass
class Scheduler:
    """调度器：到点触发一次拉目录，304 跳过重算，失败隔离。

    ``fetcher`` 是可注入函数，返回 ``(entries, not_modified)``；产品代码接
    region_api adapter（304 抛 ``NotModified``），测试注入替身。
    """

    fetcher: object | None = None
    schedule: Schedule = Schedule.WEEKLY
    events: list[str] = field(default_factory=list)
    last_run: datetime | None = None

    @property
    def interval(self) -> timedelta:
        """调度间隔：日调度一天，周调度七天。"""
        return timedelta(days=1 if self.schedule is Schedule.DAILY else 7)

    def due(self, now: datetime | None = None) -> bool:
        """是否到点：从未跑过就立刻跑，否则按日/周间隔判断。"""
        moment = now or datetime.now()
        if self.last_run is None:
            return True
        return moment - self.last_run >= self.interval

    def trigger(self, now: datetime | None = None) -> dict:
        """触发一次调度，返回执行结果（绝不抛异常到主进程）。"""
        moment = now or datetime.now()
        try:
            if self.fetcher is None:
                raise RuntimeError("未配置取数函数")
            result = self.fetcher()
            if isinstance(result, tuple) and len(result) == 2:
                _entries, not_modified = result
            else:
                not_modified = False
            self.last_run = moment
            if not_modified:
                self.events.append("目录未变，跳过本轮重算")
                return {"ran": False, "skipped": True, "message": "目录未变"}
            self.events.append("本轮重算完成")
            return {"ran": True, "skipped": False, "message": "本轮重算完成"}
        except Exception as exc:  # noqa: BLE001 - 调度失败隔离，不中断常驻进程
            # 区域适配器的 304 异常按类名识别，避免 UI 层反向依赖 adapter。
            if type(exc).__name__ == "NotModified":
                self.last_run = moment
                self.events.append("目录未变，跳过本轮重算")
                return {"ran": False, "skipped": True, "message": "目录未变"}
            self.events.append(f"调度失败：{exc}")
            logger.warning("调度失败（已隔离）：%s", exc)
            return {
                "ran": False,
                "skipped": False,
                "error": str(exc),
                "message": "调度失败，进程继续常驻",
            }

    def menu(self) -> tuple[str, ...]:
        """托盘右键菜单文案。"""
        return TRAY_MENU
