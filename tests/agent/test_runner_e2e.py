"""Task 31：端到端「拉今日目录」（取数→三层校验→归因→终答，字段齐全可回放）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.adapters.file_drop import FileDropSource  # noqa: E402
from alliance_dir.agent.runner import run_once  # noqa: E402
from alliance_dir.catalog.entities import ObjectType  # noqa: E402
from alliance_dir.validation.dictionary import DictionaryStore  # noqa: E402
from alliance_dir.validation.engine import JudgeContext  # noqa: E402


def test_端到端一次跑通():
    entries = FileDropSource(ROOT / "tests" / "samples").fetch()
    store = DictionaryStore()
    store.seed([e.code for e in entries if e.object_type is ObjectType.ORG], version="sample")
    ctx = JudgeContext(dictionary=store, known_parents={e.code for e in entries},
                       parent_status={e.code: e.status.value for e in entries})
    result = run_once(entries, ctx, gateway=None)
    assert result.verdicts, "真实样例应产出差异"
    assert result.final_answer["final_answer"] is True


def test_终答字段齐全():
    entries = FileDropSource(ROOT / "tests" / "samples").fetch()
    store = DictionaryStore()
    store.seed([e.code for e in entries if e.object_type is ObjectType.ORG], version="sample")
    ctx = JudgeContext(dictionary=store, known_parents={e.code for e in entries})
    result = run_once(entries, ctx, gateway=None)
    for row in result.final_answer["verdicts"]:
        # 九列：层/对象类型/编码/名称/依据条款/报文行号/建议动作/置信度/状态
        assert len(row) == 9
        assert row[0] and row[4] and row[5].isdigit() and row[6] and row[7] and row[8]


def test_步骤账可回放且无未勾选出站():
    entries = FileDropSource(ROOT / "tests" / "samples").fetch()
    store = DictionaryStore()
    store.seed([e.code for e in entries if e.object_type is ObjectType.ORG], version="sample")
    ctx = JudgeContext(dictionary=store, known_parents={e.code for e in entries})
    result = run_once(entries, ctx, gateway=None)
    snapshot1 = result.ledger.replay_json()
    snapshot2 = result.ledger.replay_json()
    assert snapshot1 == snapshot2
    assert "Idempotency-Key" not in snapshot1
