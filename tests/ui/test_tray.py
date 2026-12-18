"""Task 41：托盘调度三例（触发一次 / ETag 304 跳过 / 失败隔离）。"""

from __future__ import annotations

from datetime import datetime, timedelta

from alliance_dir.ui.tray import Schedule, TrayActions, TRAY_MENU, Scheduler


def test_menu_and_daily_weekly_due() -> None:
    assert tuple(action.value for action in TrayActions) == TRAY_MENU
    assert TRAY_MENU == ("立即核查", "导出整改单", "退出")

    now = datetime(2026, 11, 22, 9, 0)
    dummy = lambda: (["H33010600001"], False)  # noqa: E731 - 测试替身
    daily = Scheduler(fetcher=dummy, schedule=Schedule.DAILY)
    assert daily.due(now)  # 从未跑过，立刻触发
    daily.trigger(now)
    assert not daily.due(now + timedelta(hours=23))
    assert daily.due(now + timedelta(hours=25))

    weekly = Scheduler(fetcher=dummy, schedule=Schedule.WEEKLY)
    weekly.trigger(now)
    assert not weekly.due(now + timedelta(days=6))
    assert weekly.due(now + timedelta(days=8))


def test_fetch_once_and_304_skip_recompute() -> None:
    calls: list[int] = []

    def fetch() -> tuple[list[str], bool]:
        calls.append(1)
        return (["H33010600001"], True)

    scheduler = Scheduler(fetcher=fetch)
    result = scheduler.trigger()
    assert result == {"ran": False, "skipped": True, "message": "目录未变"}
    assert len(calls) == 1
    assert scheduler.events[-1] == "目录未变，跳过本轮重算"

    class NotModified(Exception):
        pass

    def fetch_304() -> list[str]:
        raise NotModified("etag matched")

    scheduler = Scheduler(fetcher=fetch_304)
    assert scheduler.trigger()["skipped"] is True
    assert "目录未变" in scheduler.events[-1]


def test_scheduler_failure_is_isolated() -> None:
    def broken() -> None:
        raise RuntimeError("接口不可达")

    scheduler = Scheduler(fetcher=broken)
    result = scheduler.trigger()  # 不抛异常到主进程
    assert result["ran"] is False
    assert result["skipped"] is False
    assert "接口不可达" in result["error"]
    assert "继续常驻" in result["message"]
    assert any("调度失败" in event for event in scheduler.events)
