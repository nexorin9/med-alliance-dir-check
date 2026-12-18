"""Task 28：多步推进 / max_steps 护栏 / 终答收束。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.agent.runner import run_once  # noqa: E402
from alliance_dir.gateway.model_gateway import ModelGateway  # noqa: E402
from alliance_dir.validation.dictionary import DictionaryStore  # noqa: E402
from alliance_dir.validation.engine import JudgeContext  # noqa: E402


class Resp:
    def __init__(self, tool, args=None):
        self.status_code = 200
        content = json.dumps({"thought": "x", "tool": tool, "arguments": args or {}})
        self._body = {"choices": [{"message": {"content": content}}], "usage": {}}

    def json(self):
        return self._body


class Client:
    def __init__(self, tools):
        self.tools = list(tools)

    def post(self, *a, **k):
        return Resp(self.tools.pop(0), {"code": "H33010600012", "object_type": "org"})


def _ctx():
    d = DictionaryStore()
    d.seed(["H33010600012"], version="v1")
    return JudgeContext(dictionary=d, known_parents=set(), parent_status={})


def _entry():
    return {"object_type": "org", "code": "H33010600012", "name": "总院", "area_code": "330106",
            "status": "active", "version": "v1", "effective_date": "2026-11-22", "raw_line": 3}


def test_终答收束():
    gw = ModelGateway(base_url="https://m.example", api_key="k", model="m",
                      client=Client(["final_answer"]))
    result = run_once([_entry()], _ctx(), gateway=gw)
    assert result.final_answer["final_answer"] is True
    assert any(s.tool == "submit_structured_conclusion" and s.is_final for s in result.ledger.steps)


def test_护栏触发安全失败():
    gw = ModelGateway(base_url="https://m.example", api_key="k", model="m",
                      client=Client(["check_structure"] * 20))
    result = run_once([_entry()], _ctx(), gateway=gw, max_steps=3)
    assert result.interrupted
    assert "编排中断" in json.dumps(result.final_answer, ensure_ascii=False)


def test_多步推进记录步骤账():
    gw = ModelGateway(base_url="https://m.example", api_key="k", model="m",
                      client=Client(["check_structure", "check_structure", "final_answer"]))
    result = run_once([_entry()], _ctx(), gateway=gw)
    assert len(result.ledger) >= 3
    assert not result.interrupted
