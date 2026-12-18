"""Task 30：模型不可达时差异照出 / 归因留空标待人工判定 / 无自动提交请求体。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.agent.memory import DEGRADED_MARKER  # noqa: E402
from alliance_dir.agent.runner import run_once  # noqa: E402
from alliance_dir.validation.dictionary import DictionaryStore  # noqa: E402
from alliance_dir.validation.engine import JudgeContext  # noqa: E402


def _ctx():
    d = DictionaryStore()
    d.seed(["H33010600012"], version="v1")
    return JudgeContext(dictionary=d, known_parents=set(), parent_status={})


def _entry():
    # 一条机构码末位非数字 → 结构层差异
    return {"object_type": "org", "code": "H3301060001X", "name": "错码机构", "area_code": "330106",
            "status": "active", "version": "v1", "effective_date": "2026-11-22", "raw_line": 6}


def test_无网关自动降级差异照出():
    result = run_once([_entry()], _ctx(), gateway=None)
    assert result.degraded
    assert result.verdicts  # 差异仍产出
    assert any(s.tool == DEGRADED_MARKER for s in result.ledger.steps)


def test_降级归因留空标待人工判定():
    result = run_once([_entry()], _ctx(), gateway=None)
    assert all(v.needs_manual for v in result.verdicts)
    assert all(v.status == "待人工判定" for v in result.verdicts)
    assert all(v.confidence == "低" for v in result.verdicts)


def test_降级无自动提交请求体():
    result = run_once([_entry()], _ctx(), gateway=None)
    # 降级路径不出站：final_answer 里的 verdicts 是本地差异单，无 change_request 请求体
    assert "change_request" not in str(result.final_answer)
    assert "Idempotency-Key" not in str(result.final_answer)
