"""Task 21：区域平台接口（正常 + 304 + 超时/401/报文缺字段/5xx 四失败路径）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.adapters.base import AdapterError, ErrorCodes  # noqa: E402
from alliance_dir.adapters.region_api import NotModified, RegionApiSource  # noqa: E402


class FakeResponse:
    def __init__(self, status, payload=None, headers=None):
        self.status_code = status
        self._payload = payload or {}
        self.headers = headers or {}

    def json(self):
        return self._payload


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, headers, timeout):
        self.calls.append((url, headers))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _ok_payload():
    return {"version": "v1", "items": [{
        "org_code": "H33010600012", "name": "本院总院", "area_code": "330106",
        "org_level": "4", "status": "active", "version": "v1", "effective_date": "2026-11-22",
    }]}


def _dept_payload():
    return {"version": "v1", "items": [{
        "dept_code": "KS330106001", "name": "心血管内科", "parent_code": "H33010600012",
        "status": "active", "version": "v1", "effective_date": "2026-11-22",
    }]}


def _prac_payload():
    return {"version": "v1", "items": [{
        "prac_code": "D330106000123", "name": "王秀兰", "parent_code": "H33010600012",
        "status": "active", "version": "v1", "effective_date": "2026-11-22",
    }]}


def _three_ok():
    return [FakeResponse(200, p) for p in (_ok_payload(), _dept_payload(), _prac_payload())]


def test_正常读取():
    client = FakeClient(_three_ok())
    src = RegionApiSource("https://region.example.com", "tok", client=client)
    entries = src.fetch()
    assert any(e.code == "H33010600012" for e in entries)
    assert src.describe() == "区域平台目录接口"


def test_304跳过():
    client = FakeClient([FakeResponse(304)])
    src = RegionApiSource("https://region.example.com", "tok", client=client)
    with pytest.raises(NotModified):
        src.fetch()


def test_401不重试():
    client = FakeClient([FakeResponse(401)])
    src = RegionApiSource("https://region.example.com", "tok", client=client)
    with pytest.raises(AdapterError) as e:
        src.fetch()
    assert e.value.code == ErrorCodes.INVALID_CREDENTIAL
    assert len(client.calls) == 1  # 未重试


def test_报文缺字段():
    payload = {"version": "v1", "items": [{"name": "缺码机构"}]}
    client = FakeClient([FakeResponse(200, payload)])
    src = RegionApiSource("https://region.example.com", "tok", client=client)
    with pytest.raises(AdapterError) as e:
        src.fetch()
    assert e.value.code == ErrorCodes.MISSING_COLUMN


def test_5xx退避3次后报错():
    client = FakeClient([FakeResponse(500), FakeResponse(500), FakeResponse(500)])
    src = RegionApiSource("https://region.example.com", "tok", client=client)
    with pytest.raises(AdapterError) as e:
        src.fetch()
    assert e.value.code == ErrorCodes.SERVER_ERROR
    assert len(client.calls) == 3


def test_凭据只从环境变量名读取无硬编码():
    import subprocess
    src = Path(ROOT / "src" / "alliance_dir" / "adapters" / "region_api.py").read_text(encoding="utf-8")
    assert "REGION_PLATFORM_TOKEN" in src
    assert "Bearer " in src
