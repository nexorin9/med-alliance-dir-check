"""Task 33：SQLite 台账写入 / 只增不改 / v1→v3 迁移。"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path: sys.path.insert(0, str(ROOT / "src"))
from alliance_dir.workflow.ledger import Ledger, EventRow, SCHEMA_VERSION, init_db, migrate

def test_四表齐全与版本():
    d = ROOT / "tests" / "_tmp_ledger.db"
    d.unlink(missing_ok=True)
    conn = init_db(d)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"items","events","steps","snapshots","receipts"} <= tables
    assert conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0] == str(SCHEMA_VERSION)
    conn.close(); d.unlink(missing_ok=True)

def test_只增不改():
    d = ROOT / "tests" / "_tmp_ledger.db"
    d.unlink(missing_ok=True)
    led = Ledger(d)
    led.add_item("i1","org","H1",3,"结构层","条款","建议","待确认")
    led.append_event(EventRow("i1","state_change",{"to":"已提交"}))
    led.append_event(EventRow("i1","state_change",{"to":"已回执"}))
    assert led.item_count() == 1
    assert len(led.events_for("i1")) == 2  # 原行不改，事件只增
    led.close(); d.unlink(missing_ok=True)

def test_v1到v3迁移():
    import sqlite3
    d = ROOT / "tests" / "_tmp_migrate.db"
    d.unlink(missing_ok=True)
    conn = sqlite3.connect(str(d))
    conn.execute("CREATE TABLE receipts(change_request_id TEXT PRIMARY KEY, receipt_no TEXT)")
    conn.commit()
    assert migrate(conn, 1) == 3
    cols = {r[1] for r in conn.execute("PRAGMA table_info(receipts)")}
    assert "raw_payload" in cols
    conn.close(); d.unlink(missing_ok=True)
