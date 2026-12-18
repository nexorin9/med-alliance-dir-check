"""Task 27：8 件受控工具逐件可调用 + 返回符合契约 + 不直接写台账。"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.agent import tools as T  # noqa: E402


def test_八件工具齐备():
    for name in T.TOOL_NAMES:
        assert hasattr(T, name)
    assert len(T.TOOL_NAMES) == 8


def test_结构层工具():
    result = T.check_structure("H3301060001X", "org")
    assert result["verdicts"]  # 末位 X 应判结构层


def test_字典层工具():
    result = T.check_dictionary("H33010600012", ["H33010600012"])
    assert result["status"] == "命中"


def test_业务层工具():
    result = T.check_business("H33010600012", "330202")
    assert result["verdicts"]  # 市级不一致


def test_歧义工具():
    a = {"object_type": "org", "code": "H1", "name": "同名", "raw_line": 3, "status": "active"}
    b = {"object_type": "org", "code": "H2", "name": "同名", "raw_line": 7, "status": "active"}
    result = T.find_ambiguity_conflicts([a, b], [])
    assert any(x["kind"] == "同名多码" for x in result)


def test_终答工具():
    result = T.submit_structured_conclusion([{"layer": "结构层"}], raw_line=6)
    assert result["final_answer"] is True
    assert result["verdict_count"] == 1


def test_工具不直接写SQLite():
    src = inspect.getsource(T)
    assert "sqlite3" not in src
    assert "INSERT" not in src and "UPDATE" not in src
