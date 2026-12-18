"""多步编排循环（Task 28 / 30 / 31）。

生成 → 解析 → 执行 → 观测；每步只允许调用白名单工具；max_steps 护栏超限
即安全失败（停止并出已积累差异、标「编排中断」），不静默继续；终答判定：
命中 final_answer 才收束。模型不可达时走固定三层校验序列降级，归因留空标
「待人工判定」，步骤账记 model_unavailable，不推进状态、不自动提交。
明确不移植「模型生成 Python 再本地执行」——本模块无任意代码执行入口。
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from ..gateway.model_gateway import ModelGateway, ModelUnavailable
from ..validation.engine import JudgeContext, entry_from_dict, judge_entry
from ..validation.verdicts import CONFIDENCE_LOW, STATUS_PENDING_MANUAL, Verdict
from .memory import DEGRADED_MARKER, StepLedger, StepRecord

__all__ = ["RunResult", "OrchestrationInterrupted", "run_once", "run_degraded"]

DEFAULT_MAX_STEPS = 12


class OrchestrationInterrupted(RuntimeError):
    """max_steps 超限，安全失败（保留已积累差异）。"""

    def __init__(self, message: str, verdicts: list[Verdict]) -> None:
        super().__init__(message)
        self.verdicts = verdicts


@dataclass
class RunResult:
    """一次「拉今日目录」的结果。"""

    verdicts: list[Verdict]
    ledger: StepLedger
    degraded: bool
    interrupted: bool
    final_answer: dict

    def as_dict(self) -> dict:
        return {
            "verdict_count": len(self.verdicts),
            "degraded": self.degraded,
            "interrupted": self.interrupted,
            "final_answer": self.final_answer,
            "trace": self.ledger.replay(),
        }


def _mark_manual(verdict: Verdict) -> Verdict:
    """降级时把判定标记为「待人工判定」（归因说明留空、置信度低）。"""
    from dataclasses import replace
    return replace(
        verdict, confidence=CONFIDENCE_LOW, status=STATUS_PENDING_MANUAL,
        needs_manual=True, unverified=True,
    )


def _dispatch(tool_name: str, arguments: dict, ctx: JudgeContext) -> object:
    """白名单工具分派（只调 adapters / validation 已有能力）。"""
    if tool_name not in {
        "fetch_region_directory", "fetch_local_directory", "lookup_code_dict",
        "check_structure", "check_dictionary", "check_business",
        "find_ambiguity_conflicts", "submit_structured_conclusion",
    }:
        raise ValueError(f"非白名单工具：{tool_name}")

    from . import tools as T

    if tool_name == "check_structure":
        return T.check_structure(arguments["code"], arguments["object_type"])
    if tool_name == "check_dictionary":
        return T.check_dictionary(arguments["code"], arguments.get("dictionary_codes", []))
    if tool_name == "check_business":
        return T.check_business(arguments["code"], arguments["area_code"])
    if tool_name == "find_ambiguity_conflicts":
        return T.find_ambiguity_conflicts(arguments.get("local_entries", []), arguments.get("region_entries", []))
    if tool_name == "submit_structured_conclusion":
        return T.submit_structured_conclusion(arguments.get("verdicts", []), arguments.get("raw_line", 0))
    if tool_name == "fetch_local_directory":
        return T.fetch_local_directory(arguments["sample_path"])
    if tool_name == "lookup_code_dict":
        return T.lookup_code_dict(arguments["code"], arguments.get("dictionary_version", "local"))
    if tool_name == "fetch_region_directory":
        return T.fetch_region_directory(arguments.get("source_kind", "org"))
    raise ValueError(tool_name)


def run_degraded(entries: list, ctx: JudgeContext, ledger: StepLedger) -> list[Verdict]:
    """Task 30：模型不可达时的固定三层校验序列降级。

    归因留空并标「待人工判定」，步骤账记 model_unavailable 与最终错误码、
    重试次数；禁止推进业务状态与自动提交。
    """
    ledger.append(StepRecord(
        step=len(ledger) + 1, tool=DEGRADED_MARKER, arguments={}, result=None,
        elapsed_ms=0.0, token_usage={}, error="model_unavailable", is_final=False,
    ))
    verdicts: list[Verdict] = []
    for raw in entries:
        entry = raw if hasattr(raw, "code") else entry_from_dict(raw)
        layer_verdicts = judge_entry(entry, ctx)
        for v in layer_verdicts:
            # 归因留空：保留层/报文行/建议，但置信度降为低并强制人工
            verdicts.append(Verdict(
                layer=v.layer, basis=v.basis, raw_line=v.raw_line,
                object_type=v.object_type, code=v.code, name=v.name,
                rule_id=v.rule_id, confidence=CONFIDENCE_LOW,
                status=STATUS_PENDING_MANUAL, needs_manual=True,
                unverified=True, suggested_action=v.suggested_action,
            ))
        ledger.append(StepRecord(
            step=len(ledger) + 1, tool="check_structure", arguments={"code": entry.code},
            result={"raw_line": entry.raw_line}, elapsed_ms=0.0, token_usage={},
            error="", is_final=False,
        ))
    return verdicts


def run_once(
    entries: list,
    ctx: JudgeContext,
    gateway: ModelGateway | None = None,
    max_steps: int = DEFAULT_MAX_STEPS,
    model_messages: list[dict] | None = None,
) -> RunResult:
    """一次端到端编排：取数 → 三层校验 → 归因 → 终答出差异单。

    ``gateway`` 为 None 或不可达时自动走降级序列。每个模型步骤的执行结果
    落步骤账；模型返回非终答则继续下一轮，直到命中 final_answer 或护栏触发。
    """
    ledger = StepLedger()
    accumulated: list[Verdict] = []

    # 确定性基线：先把三层校验结果算出来（不依赖模型）
    baseline_entries = [
        e if hasattr(e, "code") else entry_from_dict(e) for e in entries
    ]
    ctx_all = JudgeContext(
        dictionary=ctx.dictionary, known_parents=ctx.known_parents,
        parent_status=ctx.parent_status, category_dict=ctx.category_dict,
        all_entries=baseline_entries, dictionary_available=ctx.dictionary_available,
        model_available=ctx.model_available,
    )
    from ..validation.engine import judge_batch
    baseline = judge_batch(baseline_entries, ctx_all)
    accumulated.extend(baseline)

    degraded = False
    interrupted = False
    final_answer: dict = {
        "final_answer": True, "verdict_count": len(accumulated),
        "verdicts": [v.as_export_row() for v in accumulated],
    }

    if gateway is None or not ctx.model_available:
        degraded = True
        run_degraded(baseline_entries, ctx, ledger)
        # 降级语义：差异照出但归因留空——所有判定强制标「待人工判定」、置信度降为低
        accumulated = [_mark_manual(v) for v in accumulated]
        final_answer["verdicts"] = [v.as_export_row() for v in accumulated]
        ledger.append(StepRecord(
            step=len(ledger) + 1, tool="submit_structured_conclusion",
            arguments={"verdicts": [v.as_export_row() for v in accumulated]},
            result=final_answer, elapsed_ms=0.0, token_usage={}, error="", is_final=True,
        ))
        return RunResult(accumulated, ledger, degraded, interrupted, final_answer)

    # 有网关：按模型指令逐步执行白名单工具
    steps = 0
    try:
        while steps < max_steps:
            started = time.perf_counter()
            response = gateway.chat(model_messages or [{"role": "user", "content": "请逐步核查目录差异"}])
            tool_name = response.get("tool", "")
            arguments = response.get("arguments", {}) or {}
            if tool_name == "final_answer" or tool_name == "submit_structured_conclusion":
                result = _dispatch("submit_structured_conclusion",
                                   {"verdicts": [v.as_export_row() for v in accumulated]}, ctx)
                ledger.append(StepRecord(
                    step=steps + 1, tool="submit_structured_conclusion",
                    arguments=arguments, result=result,
                    elapsed_ms=(time.perf_counter() - started) * 1000,
                    token_usage=response.get("_usage", {}), error="", is_final=True,
                ))
                final_answer = result  # type: ignore[assignment]
                break
            result = _dispatch(tool_name, arguments, ctx)
            ledger.append(StepRecord(
                step=steps + 1, tool=tool_name, arguments=arguments, result=result,
                elapsed_ms=(time.perf_counter() - started) * 1000,
                token_usage=response.get("_usage", {}), error="", is_final=False,
            ))
            steps += 1
        else:
            interrupted = True
            final_answer["interrupted"] = True
            final_answer["interrupted_reason"] = "编排中断（max_steps 超限）"
    except ModelUnavailable as exc:
        degraded = True
        run_degraded(baseline_entries, ctx, ledger)
        accumulated = [_mark_manual(v) for v in accumulated]
        final_answer["verdict_count"] = len(accumulated)
        final_answer["verdicts"] = [v.as_export_row() for v in accumulated]
    except ValueError as exc:
        # 非白名单工具被拒：记入步骤账，安全失败
        ledger.append(StepRecord(
            step=steps + 1, tool="invalid_tool", arguments={}, result=None,
            elapsed_ms=0.0, token_usage={}, error=str(exc), is_final=False,
        ))
        interrupted = True
        final_answer["interrupted"] = True

    return RunResult(accumulated, ledger, degraded, interrupted, final_answer)
