"""台账只读视图（Task 39/40）：给主屏喂差异行与步骤账投影。

本模块只执行 ``SELECT``。业务状态写入只走 workflow 层，界面层不得从这里
反向写台账；缺名称时留空，不猜原始目录条目。
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from .table_model import DiffRow

__all__ = ["load_diff_rows", "load_step_records", "load_metrics"]


def load_diff_rows(conn: sqlite3.Connection, names: dict[str, str] | None = None) -> list[DiffRow]:
    """只读查询差异项台账，投影为七列差异行。"""
    known = dict(names or {})
    cursor = conn.execute(
        "SELECT object_type, code, raw_line, layer, basis, suggested_action, status "
        "FROM items ORDER BY raw_line, code"
    )
    return [
        DiffRow(
            layer=row[3] or "",
            object_type=row[0],
            code=row[1],
            name=known.get(row[1], ""),
            basis=row[4] or "",
            raw_line=int(row[2]),
            suggested_action=row[5] or "",
            status=row[6],
        )
        for row in cursor.fetchall()
    ]


def load_step_records(conn: sqlite3.Connection, round_id: str = "") -> list[dict[str, Any]]:
    """只读查询步骤账（按 seq 回放顺序）。"""
    if round_id:
        rows = conn.execute(
            "SELECT payload FROM steps WHERE round_id=? ORDER BY seq", (round_id,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT payload FROM steps ORDER BY seq").fetchall()
    return [json.loads(row[0]) for row in rows]


def load_metrics(conn: sqlite3.Connection) -> dict[str, int]:
    """只读统计顶部三个数字块需要的条数。"""
    open_count = conn.execute(
        "SELECT COUNT(*) FROM items WHERE status NOT IN ('已闭环','已忽略')"
    ).fetchone()[0]
    submitted = conn.execute(
        "SELECT COUNT(*) FROM events WHERE event_type='submitted'"
    ).fetchone()[0]
    receipted = conn.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]
    return {
        "open": int(open_count),
        "submitted": int(submitted),
        "receipted": int(receipted),
    }
