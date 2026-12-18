"""Task 26：工具契约（schema 快照一致 + 非法入参执行前被拒）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import pytest  # noqa: E402
from alliance_dir.agent.contracts import INVALID_TOOL_ARGS, ToolError, tool, tool_registry  # noqa: E402


@tool("示例加法")
def example_add(a: int, b: int = 2) -> int:
    """加法示例。"""
    return a + b


def test_schema快照一致():
    spec = tool_registry["example_add"]
    assert spec.inputs_schema["properties"] == {
        "a": {"type": "integer"}, "b": {"type": "integer"},
    }
    assert spec.inputs_schema["required"] == ["a"]
    assert spec.output_schema == {"type": "integer"}
    assert spec.as_dict()["name"] == "example_add"


def test_合法调用():
    assert example_add(3, 4) == 7
    assert example_add(3) == 5


def test_非法入参类型不符():
    with pytest.raises(ToolError) as e:
        example_add("not int", 4)
    assert e.value.code == INVALID_TOOL_ARGS


def test_多余字段被拒():
    with pytest.raises(ToolError) as e:
        example_add(1, b=2, c=3)
    assert e.value.code == INVALID_TOOL_ARGS


def test_工具未被执行():
    calls = []

    @tool("计数")
    def counted(x: int) -> int:
        calls.append(x)
        return x

    with pytest.raises(ToolError):
        counted(x="bad")
    assert calls == []
