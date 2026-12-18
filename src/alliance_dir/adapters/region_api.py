"""区域平台目录接口（Task 21）：GET 三端点 + ETag/304 + 失败路径。

GET {BASE_URL}/open/v1/directory/organizations|departments|practitioners，
Authorization: Bearer $REGION_PLATFORM_TOKEN，可选 If-None-Match；304 = 目录
未变跳过本轮重算。凭据只从环境变量读，代码内无硬编码密钥；替身只在测试中
显式启用，默认直连真实端点。
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from ..catalog.entities import CatalogEntry, ObjectType, Status
from .base import AdapterError, DirectorySnapshot, ErrorCodes, require_fields

__all__ = ["RegionApiSource", "NotModified", "parse_region_item"]

ENDPOINTS = {
    "org": "/open/v1/directory/organizations",
    "dept": "/open/v1/directory/departments",
    "practitioner": "/open/v1/directory/practitioners",
}
MAX_RETRIES = 3


class NotModified(Exception):
    """304：目录未变，本轮跳过重算并回读上轮快照。"""


def parse_region_item(raw: dict, object_type: str, default_version: str = "") -> CatalogEntry:
    """把区域平台报文条目解析为 CatalogEntry（缺字段显式报缺列）。"""
    code_key = {"org": "org_code", "dept": "dept_code", "practitioner": "prac_code"}[object_type]
    record = {
        "object_type": object_type,
        "code": str(raw.get(code_key, "") or ""),
        "name": str(raw.get("name", "") or raw.get("org_name", "") or raw.get("dept_name", "") or raw.get("prac_name", "") or ""),
        "parent_code": (str(raw["parent_code"]) if raw.get("parent_code") else None),
        "status": str(raw.get("status", "active") or "active"),
        "org_level": (str(raw["org_level"]) if raw.get("org_level") else None),
        "area_code": (str(raw["area_code"]) if raw.get("area_code") else None),
        "version": str(raw.get("version", default_version) or default_version),
        "effective_date": str(raw.get("effective_date", "") or ""),
        "raw_line": int(raw.get("raw_line", 0) or 0),
    }
    require_fields(record, source="区域平台接口")
    status = Status(record["status"]) if record["status"] in {s.value for s in Status} else Status.ACTIVE
    return CatalogEntry(
        object_type=ObjectType(object_type), code=record["code"], name=record["name"],
        parent_code=record["parent_code"], status=status,
        org_level=record["org_level"], area_code=record["area_code"],
        version=record["version"], effective_date=record["effective_date"],
        raw_line=record["raw_line"],
    )


@dataclass
class RegionApiSource:
    """区域平台目录读取源。

    ``client`` 是可注入的 HTTP 客户端，接口 ``get(url, headers, timeout) -> Response``，
    Response 需有 ``status_code`` / ``headers`` / ``json()``。产品代码用 httpx
    同步客户端直连真实端点；测试注入替身。默认路径不含任何 localhost 替身。
    """

    base_url: str
    token: str
    client: object | None = None
    etag: str | None = None
    timeout: float = 10.0

    def describe(self) -> str:
        return "区域平台目录接口"

    def _get(self, path: str) -> object:
        if not self.base_url or not self.token:
            raise AdapterError(
                ErrorCodes.INVALID_CREDENTIAL,
                "REGION_PLATFORM_BASE_URL / REGION_PLATFORM_TOKEN 未配置",
                "取数层",
            )
        if self.client is None:
            import httpx
            self.client = httpx.Client(timeout=self.timeout)
        headers = {"Authorization": f"Bearer {self.token}"}
        if self.etag:
            headers["If-None-Match"] = self.etag
        url = self.base_url.rstrip("/") + path
        for attempt in range(MAX_RETRIES):
            try:
                response = self.client.get(url, headers=headers, timeout=self.timeout)  # type: ignore[attr-defined]
            except TimeoutError as exc:
                if attempt == MAX_RETRIES - 1:
                    raise AdapterError(ErrorCodes.TIMEOUT, f"请求超时：{exc}", "取数层", True) from exc
                time.sleep(0.01 * (2 ** attempt))
                continue
            status = response.status_code  # type: ignore[attr-defined]
            if status in (401, 403):
                raise AdapterError(ErrorCodes.INVALID_CREDENTIAL, f"凭据无效 HTTP {status}（不重试）", "取数层")
            if status == 304:
                raise NotModified("目录未变，跳过本轮重算")
            if 500 <= status < 600:
                if attempt == MAX_RETRIES - 1:
                    raise AdapterError(ErrorCodes.SERVER_ERROR, f"服务端 HTTP {status}（退避 3 次后失败）", "取数层", True)
                time.sleep(0.01 * (2 ** attempt))
                continue
            if status >= 400:
                raise AdapterError(ErrorCodes.MALFORMED_MESSAGE, f"HTTP {status}", "取数层")
            return response
        raise AdapterError(ErrorCodes.SERVER_ERROR, "重试耗尽", "取数层", True)

    def fetch(self) -> list[CatalogEntry]:
        entries: list[CatalogEntry] = []
        for object_type, path in ENDPOINTS.items():
            response = self._get(path)
            etag = getattr(response, "headers", {}).get("ETag") or getattr(response, "headers", {}).get("etag")
            if etag:
                self.etag = etag
            try:
                payload = response.json()
            except Exception as exc:  # noqa: BLE001
                raise AdapterError(ErrorCodes.MALFORMED_MESSAGE, f"报文不可解析：{exc}", "取数层") from exc
            items = payload.get("items", []) if isinstance(payload, dict) else []
            version = payload.get("version", "") if isinstance(payload, dict) else ""
            for index, item in enumerate(items, start=1):
                row = dict(item)
                row.setdefault("raw_line", index)
                entries.append(parse_region_item(row, object_type, version))
        return entries

    def snapshot(self) -> DirectorySnapshot:
        return DirectorySnapshot.now(self.etag or "region-live", "unknown", "region_api", 0)
