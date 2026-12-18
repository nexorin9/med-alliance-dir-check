"""单一 ModelGateway（Task 25）：OpenAI-compatible 协议 + 退避 + 审计元数据 + 不可达降级。

业务层零厂商 SDK 依赖；base_url / api_key / model / timeout 四项配置化
（环境变量 MODEL_BASE_URL / MODEL_API_KEY / MODEL_NAME / MODEL_TIMEOUT）。
请求用 response_format=json_schema 约束 thought + tool + arguments 三字段；
429 / 5xx / 超时指数退避 3 次（基数 2、带抖动），401 / 403 不重试。
模型不可达时由上层走三层校验序列降级，本网关只记录可审计元数据并抛错。
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

__all__ = [
    "CallMeta", "ModelUnavailable", "ModelGateway", "RESPONSE_SCHEMA", "MAX_RETRIES",
]

MAX_RETRIES = 3

#: response_format=json_schema 约束的结构化输出形状（spec.md §2）
RESPONSE_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "thought": {"type": "string"},
        "tool": {"type": "string"},
        "arguments": {"type": "object", "additionalProperties": True},
    },
    "required": ["thought", "tool", "arguments"],
    "additionalProperties": False,
}


@dataclass
class CallMeta:
    """可审计调用元数据（落步骤账）。"""

    model: str
    elapsed_ms: float
    token_usage: dict
    is_final: bool
    error_code: str = ""
    attempts: int = 1

    def to_dict(self) -> dict:
        return {
            "model": self.model, "elapsed_ms": round(self.elapsed_ms, 2),
            "token_usage": self.token_usage, "is_final": self.is_final,
            "error_code": self.error_code, "attempts": self.attempts,
        }


class ModelUnavailable(RuntimeError):
    """模型不可达（超时 / 连接失败 / 凭据无效 / 结构化校验失败）。"""

    def __init__(self, message: str, code: str = "model_unavailable", attempts: int = 0) -> None:
        super().__init__(message)
        self.code = code
        self.attempts = attempts


@dataclass
class ModelGateway:
    """OpenAI-compatible 网关。

    ``client`` 可注入 HTTP 客户端（测试替身）；产品代码默认用 httpx 直连
    ``{base_url}/v1/chat/completions``。默认路径不含本地协议替身，
    替身只在测试中显式注入。
    """

    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout: float = 30.0
    client: object | None = None
    last_meta: CallMeta | None = field(default=None, init=False)

    def describe(self) -> str:
        return f"ModelGateway(OpenAI-compatible, model={self.model or '未配置'})"

    def chat(self, messages: list[dict], *, force_tool: str | None = None) -> dict:
        """发起结构化对话，返回 ``{thought, tool, arguments}``。

        任何不可达路径抛 :class:`ModelUnavailable`（带错误码与重试次数），
        由上层编排走确定性降级，本方法绝不自行推进业务状态。
        """
        if not (self.base_url and self.api_key and self.model):
            raise ModelUnavailable(
                "MODEL_BASE_URL / MODEL_API_KEY / MODEL_NAME 未配置", "model_unavailable", 0
            )
        if self.client is None:
            import httpx
            self.client = httpx.Client(timeout=self.timeout)

        payload = {
            "model": self.model,
            "messages": messages,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "alliance_dir_step", "strict": True, "schema": RESPONSE_SCHEMA,
            }},
        }
        url = self.base_url.rstrip("/") + "/v1/chat/completions"
        started = time.perf_counter()
        attempts = 0
        last_error = "unknown"
        for attempt in range(MAX_RETRIES):
            attempts = attempt + 1
            try:
                response = self.client.post(  # type: ignore[attr-defined]
                    url,
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=self.timeout,
                )
            except (TimeoutError, ConnectionError) as exc:
                last_error = "timeout" if isinstance(exc, TimeoutError) else "connection_failed"
                if attempt < MAX_RETRIES - 1:
                    time.sleep(0.01 * (2 ** attempt) + random.random() * 0.005)
                    continue
                self._record(started, {}, False, last_error, attempts)
                raise ModelUnavailable(f"模型不可达：{exc}", last_error, attempts) from exc

            status = getattr(response, "status_code", 500)
            if status in (401, 403):
                self._record(started, {}, False, f"http_{status}", attempts)
                raise ModelUnavailable(f"模型凭据无效 HTTP {status}（不重试）", f"http_{status}", attempts)
            if status == 429 or 500 <= status < 600:
                last_error = f"http_{status}"
                if attempt < MAX_RETRIES - 1:
                    time.sleep(0.01 * (2 ** attempt) + random.random() * 0.005)
                    continue
                self._record(started, {}, False, last_error, attempts)
                raise ModelUnavailable(f"模型服务错误 HTTP {status}", last_error, attempts)
            if status >= 400:
                self._record(started, {}, False, f"http_{status}", attempts)
                raise ModelUnavailable(f"模型端点错误 HTTP {status}", f"http_{status}", attempts)

            parsed = self._parse_response(response)
            self._record(started, parsed.get("_usage", {}), self._is_final(parsed, force_tool), "", attempts)
            return parsed

        self._record(started, {}, False, last_error, attempts)
        raise ModelUnavailable("模型重试耗尽", last_error, attempts)

    def _parse_response(self, response) -> dict:
        try:
            body = response.json()
            content = body["choices"][0]["message"]["content"]
            import json
            parsed = json.loads(content) if isinstance(content, str) else content
        except Exception as exc:  # noqa: BLE001
            raise ModelUnavailable(f"结构化响应不可解析：{exc}", "schema_invalid", 1) from exc
        if not isinstance(parsed, dict) or not {"thought", "tool", "arguments"} <= set(parsed):
            raise ModelUnavailable("响应不合 json_schema（缺 thought/tool/arguments）", "schema_invalid", 1)
        try:
            parsed["_usage"] = body.get("usage", {})
        except Exception:  # noqa: BLE001
            pass
        return parsed

    def _is_final(self, parsed: dict, force_tool: str | None) -> bool:
        tool = parsed.get("tool", "")
        return tool == "final_answer" or tool == force_tool

    def _record(self, started: float, usage: dict, is_final: bool, error_code: str, attempts: int) -> None:
        self.last_meta = CallMeta(
            model=self.model, elapsed_ms=(time.perf_counter() - started) * 1000,
            token_usage=usage if isinstance(usage, dict) else {},
            is_final=is_final, error_code=error_code, attempts=attempts,
        )
