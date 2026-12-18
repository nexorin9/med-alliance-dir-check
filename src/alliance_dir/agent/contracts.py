"""工具契约（Task 26）：@tool 从函数签名与类型注解生成 JSON Schema。

不另写配置文件（与源产品「工具契约写在签名里」同构）；非法入参在执行前
被拒并返回 INVALID_TOOL_ARGS；生成的 schema 随步骤账留痕，可回放校验。
"""

from __future__ import annotations

import functools
import inspect
from dataclasses import dataclass
from typing import Any, Callable, get_type_hints

__all__ = ["ToolError", "INVALID_TOOL_ARGS", "ToolSpec", "tool", "tool_registry"]

INVALID_TOOL_ARGS = "INVALID_TOOL_ARGS"

_TYPE_MAP: dict[Any, str] = {
    str: "string", int: "integer", float: "number", bool: "boolean",
    list: "array", dict: "object",
}


class ToolError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    inputs_schema: dict
    output_schema: dict

    def as_dict(self) -> dict:
        return {
            "name": self.name, "description": self.description,
            "inputs": self.inputs_schema, "output": self.output_schema,
        }


#: 全局工具注册表（schema 随步骤账留痕）
tool_registry: dict[str, ToolSpec] = {}


def _annotation_schema(annotation: Any) -> dict:
    """把类型注解映射为 JSON Schema（支持 str/int/float/bool/list/dict 与可选）。"""
    origin = getattr(annotation, "__origin__", None)
    if origin is not None:  # list[str] / dict[str, Any] / X | None
        inner_args = [a for a in getattr(annotation, "__args__", ()) if a is not type(None)]
        if str(origin) == "list" or origin is list:
            item = _annotation_schema(inner_args[0]) if inner_args else {}
            return {"type": "array", "items": item}
        if origin is dict:
            return {"type": "object"}
        if inner_args:  # Optional[X] / X | None
            return _annotation_schema(inner_args[0])
    if annotation in _TYPE_MAP:
        return {"type": _TYPE_MAP[annotation]}
    if annotation is inspect.Parameter.empty:
        return {}
    return {"type": "string"}  # 未知类型保守按字符串


def tool(description: str = "") -> Callable:
    """装饰器：从签名 + 类型注解生成入参/出参 schema，并做执行前入参校验。"""

    def decorator(fn: Callable) -> Callable:
        hints = get_type_hints(fn)
        sig = inspect.signature(fn)
        properties: dict[str, dict] = {}
        required: list[str] = []
        for name, param in sig.parameters.items():
            if name in ("self", "cls"):
                continue
            schema = _annotation_schema(hints.get(name, param.annotation))
            properties[name] = schema
            if param.default is inspect.Parameter.empty:
                required.append(name)
        inputs_schema: dict[str, Any] = {
            "type": "object", "properties": properties, "required": required,
            "additionalProperties": False,
        }
        output_annotation = hints.get("return")
        output_schema = _annotation_schema(output_annotation) if output_annotation else {}
        spec = ToolSpec(
            name=fn.__name__, description=description or (fn.__doc__ or "").strip().splitlines()[0],
            inputs_schema=inputs_schema, output_schema=output_schema,
        )
        tool_registry[fn.__name__] = spec

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any):
            # 绑定位置参数到名字，做执行前校验
            try:
                bound = sig.bind(*args, **kwargs)
            except TypeError as exc:
                raise ToolError(INVALID_TOOL_ARGS, f"入参绑定失败：{exc}") from exc
            bound.apply_defaults()
            call_args = {k: v for k, v in bound.arguments.items() if k not in ("self", "cls")}
            extra = set(kwargs) - set(properties)
            if extra:
                raise ToolError(INVALID_TOOL_ARGS, f"多余字段：{sorted(extra)}")
            for name, schema in properties.items():
                if name in required and name not in call_args:
                    raise ToolError(INVALID_TOOL_ARGS, f"缺少必填字段：{name}")
                if name in call_args and not _type_ok(call_args[name], schema):
                    raise ToolError(
                        INVALID_TOOL_ARGS,
                        f"字段 {name} 类型不符：期望 {schema.get('type')}，实际 {type(call_args[name]).__name__}",
                    )
            return fn(*args, **kwargs)

        wrapper.__tool_spec__ = spec  # type: ignore[attr-defined]
        return wrapper

    return decorator


def _type_ok(value: Any, schema: dict) -> bool:
    expected = schema.get("type")
    checks = {
        "string": lambda v: isinstance(v, str),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "boolean": lambda v: isinstance(v, bool),
        "array": lambda v: isinstance(v, (list, tuple)),
        "object": lambda v: isinstance(v, dict),
    }
    if expected in checks:
        return checks[expected](value)
    return True
