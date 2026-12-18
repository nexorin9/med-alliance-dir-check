"""步骤账留痕与回放（Task 29）：工具名/入参/返回/耗时/token/报错/是否终结。

只增不改；支持按步骤序号回放整轮且输出与首轮一致；支持按差异项反查
「第几步 / 哪个工具 / 报文第几行」——整改单可回指原文的证据链。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

__all__ = ["StepRecord", "StepLedger", "DEGRADED_MARKER"]


DEGRADED_MARKER = "model_unavailable"


@dataclass(frozen=True)
class StepRecord:
    """一步的记录（只增不改）。"""

    step: int
    tool: str
    arguments: dict
    result: object
    elapsed_ms: float
    token_usage: dict
    error: str
    is_final: bool
    model_meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class StepLedger:
    """只增不改的步骤账。"""

    def __init__(self) -> None:
        self._steps: list[StepRecord] = []

    def append(self, record: StepRecord) -> None:
        self._steps.append(record)

    @property
    def steps(self) -> tuple[StepRecord, ...]:
        return tuple(self._steps)

    def __len__(self) -> int:
        return len(self._steps)

    def replay(self) -> list[dict]:
        """按步骤序号回放整轮，输出与首轮一致（直接返回快照）。"""
        return [step.to_dict() for step in self._steps]

    def replay_json(self) -> str:
        return json.dumps(self.replay(), ensure_ascii=False, sort_keys=True)

    def find_by_raw_line(self, raw_line: int) -> list[StepRecord]:
        """按差异项报文行号反查相关步骤。"""
        found: list[StepRecord] = []
        for step in self._steps:
            if step.arguments.get("raw_line") == raw_line:
                found.append(step)
                continue
            result = step.result
            if isinstance(result, dict) and result.get("raw_line") == raw_line:
                found.append(step)
                continue
            if isinstance(result, list):
                for item in result:
                    if isinstance(item, dict) and item.get("raw_line") == raw_line:
                        found.append(step)
                        break
        return found

    def describe_trace(self, raw_line: int) -> str:
        """给出「第几步 / 哪个工具 / 报文第几行」的可读链路。"""
        steps = self.find_by_raw_line(raw_line)
        if not steps:
            return f"报文第 {raw_line} 行：无步骤账记录"
        parts = [f"报文第 {raw_line} 行" for _ in steps]
        chain = []
        for step, _ in zip(steps, parts):
            chain.append(f"第 {step.step} 步 / {step.tool}")
        return " ← ".join(chain) + f"（报文第 {raw_line} 行）"

    def has_marker(self, marker: str = DEGRADED_MARKER) -> bool:
        return any(step.tool == marker or step.error == marker for step in self._steps)

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.replay_json() + "\n", encoding="utf-8")
        return target
