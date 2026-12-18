"""Task 29：步骤账回放一致 + 按差异项反查第几步/报文行。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.agent.memory import StepLedger, StepRecord  # noqa: E402


def _rec(step, tool, args, result):
    return StepRecord(step=step, tool=tool, arguments=args, result=result,
                      elapsed_ms=1.2, token_usage={"total_tokens": 10}, error="", is_final=False)


def test_回放输出一致():
    ledger = StepLedger()
    ledger.append(_rec(1, "check_structure", {"code": "H1"}, {"raw_line": 6}))
    first = ledger.replay_json()
    ledger.append(_rec(2, "check_business", {"code": "H1"}, {"raw_line": 6}))
    third = ledger.replay_json()
    # 回放整轮输出与已落步一致（只增不改）
    assert json_loads(first)[0] == json_loads(third)[0]
    assert len(ledger) == 2


def test_按差异项反查():
    ledger = StepLedger()
    ledger.append(_rec(1, "check_structure", {"code": "H1"}, {"raw_line": 6}))
    ledger.append(_rec(2, "check_business", {"code": "H1"}, {"raw_line": 9}))
    found = ledger.find_by_raw_line(6)
    assert len(found) == 1 and found[0].step == 1
    trace = ledger.describe_trace(6)
    assert "第 1 步" in trace and "check_structure" in trace and "第 6 行" in trace


def test_只增不改():
    ledger = StepLedger()
    ledger.append(_rec(1, "x", {}, {}))
    snapshot = ledger.replay()
    snapshot.clear()  # 修改返回的副本不影响内部
    assert len(ledger) == 1


def test_降级标记可查():
    ledger = StepLedger()
    ledger.append(StepRecord(step=1, tool="model_unavailable", arguments={}, result=None,
                             elapsed_ms=0, token_usage={}, error="model_unavailable", is_final=False))
    assert ledger.has_marker()


def json_loads(s):
    import json
    return json.loads(s)
