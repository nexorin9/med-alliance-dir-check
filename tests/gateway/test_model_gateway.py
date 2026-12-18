"""Task 25：ModelGateway（协议兼容 + 超时降级 + 结构化校验失败降级 + 401 不重试）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.gateway.model_gateway import (  # noqa: E402
    ModelGateway, ModelUnavailable, RESPONSE_SCHEMA,
)


class Resp:
    def __init__(self, status, content, usage=None):
        self.status_code = status
        self._body = {"choices": [{"message": {"content": content}}], "usage": usage or {}}

    def json(self):
        return self._body


class Client:
    def __init__(self, items):
        self.items = list(items)
        self.calls = 0

    def post(self, url, headers, json, timeout):
        self.calls += 1
        item = self.items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _gw(client):
    return ModelGateway(base_url="https://model.example.com", api_key="k", model="m", client=client)


def _content(tool="check_structure"):
    return json.dumps({"thought": "先查结构", "tool": tool, "arguments": {"code": "H1", "object_type": "org"}})


def test_协议兼容结构化输出():
    gw = _gw(Client([Resp(200, _content(), {"total_tokens": 42})]))
    result = gw.chat([{"role": "user", "content": "hi"}])
    assert result["tool"] == "check_structure"
    assert set(RESPONSE_SCHEMA["required"]) == {"thought", "tool", "arguments"}
    assert gw.last_meta.token_usage == {"total_tokens": 42}
    assert not gw.last_meta.is_final


def test_401不重试():
    client = Client([Resp(401, "")])
    gw = _gw(client)
    with pytest.raises(ModelUnavailable) as e:
        gw.chat([])
    assert e.value.code == "http_401"
    assert client.calls == 1


def test_超时降级重试3次():
    client = Client([TimeoutError(), TimeoutError(), TimeoutError()])
    gw = _gw(client)
    with pytest.raises(ModelUnavailable) as e:
        gw.chat([])
    assert e.value.attempts == 3
    assert client.calls == 3


def test_结构化校验失败降级():
    gw = _gw(Client([Resp(200, "这不是 JSON")]))
    with pytest.raises(ModelUnavailable) as e:
        gw.chat([])
    assert e.value.code == "schema_invalid"


def test_默认路径直连真实端点无替身():
    import inspect
    src = inspect.getsource(ModelGateway)
    assert "v1/chat/completions" in src
    assert "localhost" not in src and "127.0.0.1" not in src
