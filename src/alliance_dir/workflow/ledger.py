"""本机 SQLite 台账（Task 33）：四表 + 只增不改 + schema 迁移。

四表：差异项 / 步骤账 / 目录版本快照 / 提交回执，全部只增不改
（状态变化写事件行，原行不改）；SCHEMA_VERSION=3，提供 v1/v2→v3 迁移。
托盘常驻进程独占写入。
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

__all__ = ["SCHEMA_VERSION", "Ledger", "EventRow", "init_db", "migrate"]

SCHEMA_VERSION = 3

DDL_V3 = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
    item_id TEXT PRIMARY KEY,
    object_type TEXT NOT NULL, code TEXT NOT NULL, raw_line INTEGER NOT NULL,
    layer TEXT, basis TEXT, suggested_action TEXT, status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL, event_type TEXT NOT NULL, payload TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS steps (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    round_id TEXT, payload TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS snapshots (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    payload TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS receipts (
    change_request_id TEXT PRIMARY KEY,
    receipt_no TEXT, item_id TEXT, state TEXT, raw_payload TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_item ON events(item_id);
CREATE INDEX IF NOT EXISTS idx_events_round ON events(event_type);
CREATE INDEX IF NOT EXISTS idx_receipts_no ON receipts(receipt_no);
"""


def init_db(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.executescript(DDL_V3)
    conn.execute(
        "INSERT OR REPLACE INTO meta(key,value) VALUES('schema_version',?)", (str(SCHEMA_VERSION),)
    )
    conn.commit()
    return conn


def migrate(conn: sqlite3.Connection, from_version: int) -> int:
    """从旧版本升级到 SCHEMA_VERSION=3（幂等，缺列则补）。"""
    if from_version >= SCHEMA_VERSION:
        return SCHEMA_VERSION
    # v1 → v2：加 events 表；v2 → v3：加 receipts.raw_payload（驳回原文留存）
    conn.executescript(DDL_V3)
    cols = {row[1] for row in conn.execute("PRAGMA table_info(receipts)")}
    if "raw_payload" not in cols:
        conn.execute("ALTER TABLE receipts ADD COLUMN raw_payload TEXT")
    conn.execute(
        "INSERT OR REPLACE INTO meta(key,value) VALUES('schema_version',?)", (str(SCHEMA_VERSION),)
    )
    conn.commit()
    return SCHEMA_VERSION


@dataclass(frozen=True)
class EventRow:
    item_id: str
    event_type: str
    payload: dict


class Ledger:
    """台账写入封装（只增不改接口）。"""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.conn = init_db(self.path)

    def add_item(self, item_id: str, object_type: str, code: str, raw_line: int,
                 layer: str, basis: str, suggested_action: str, status: str) -> None:
        from datetime import datetime, timezone
        self.conn.execute(
            "INSERT OR IGNORE INTO items(item_id,object_type,code,raw_line,layer,basis,suggested_action,status,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (item_id, object_type, code, raw_line, layer, basis, suggested_action, status,
             datetime.now(timezone.utc).isoformat()),
        )
        self.conn.commit()

    def append_event(self, event: EventRow) -> None:
        """只增不改：状态变化写事件行，原行不改。"""
        from datetime import datetime, timezone
        self.conn.execute(
            "INSERT INTO events(item_id,event_type,payload,created_at) VALUES(?,?,?,?)",
            (event.item_id, event.event_type, json.dumps(event.payload, ensure_ascii=False),
             datetime.now(timezone.utc).isoformat()),
        )
        self.conn.commit()

    def events_for(self, item_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT event_type,payload,created_at FROM events WHERE item_id=? ORDER BY seq", (item_id,)
        ).fetchall()
        return [{"event_type": r[0], "payload": json.loads(r[1]), "created_at": r[2]} for r in rows]

    def item_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]

    def content_hash(self) -> str:
        """台账内容哈希（导出前后一致性校验用）。"""
        import hashlib
        blob = "\n".join(
            str(row) for row in self.conn.execute(
                "SELECT item_id,status,code FROM items ORDER BY item_id"
            ).fetchall()
        )
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def close(self) -> None:
        self.conn.close()
