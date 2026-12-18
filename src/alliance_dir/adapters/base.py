"""取数适配层基座（Task 18）：CatalogSource 协议 + 统一错误码 + 目录版本快照。

三种取数形态（HIS 只读视图 / 文件投递 / 区域平台接口）都必须产出同一
内部结构 :class:`CatalogEntry`，这是 conformance 一致性测试成立的前提。
任何 adapter 缺字段一律显式报「缺列」错误码，不静默补默认值。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Protocol

from ..catalog.entities import CatalogEntry

__all__ = [
    "ErrorCodes", "AdapterError", "DirectorySnapshot", "CatalogSource",
    "require_fields", "SOURCE_KINDS",
]

SOURCE_KINDS = ("his_view", "file_drop", "region_api", "public_dataset")


class ErrorCodes:
    """统一错误码（每类失败独立，可重试标记供上层决定退避）。"""

    CONNECTION_FAILED = "E_CONNECTION_FAILED"
    MISSING_COLUMN = "E_MISSING_COLUMN"
    ENCODING_ERROR = "E_ENCODING_ERROR"
    PERMISSION_DENIED = "E_PERMISSION_DENIED"
    TIMEOUT = "E_TIMEOUT"
    MALFORMED_MESSAGE = "E_MALFORMED_MESSAGE"
    INVALID_CREDENTIAL = "E_INVALID_CREDENTIAL"
    SHAPE_UNAVAILABLE = "E_SHAPE_UNAVAILABLE"
    SERVER_ERROR = "E_SERVER_ERROR"


#: 可重试错误码集合（429 / 5xx / 超时 / 连接失败可重试；401/403 不可重试）
RETRYABLE = frozenset({
    ErrorCodes.CONNECTION_FAILED, ErrorCodes.TIMEOUT, ErrorCodes.SERVER_ERROR,
})


class AdapterError(Exception):
    """统一错误对象（普通类，保证可作为异常被 pytest 正确捕获）。"""

    def __init__(self, code: str, message: str, failed_layer: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.failed_layer = failed_layer
        self.retryable = retryable

    @property
    def can_retry(self) -> bool:
        return self.code in RETRYABLE

    def __str__(self) -> str:
        return f"[{self.code}] {self.failed_layer}: {self.message}"


@dataclass(frozen=True)
class DirectorySnapshot:
    """目录版本快照（供步骤账留痕「当时按哪一版判的」）。"""

    version: str
    effective_date: str
    fetched_at: str
    source_kind: str
    item_count: int = 0

    @classmethod
    def now(cls, version: str, effective_date: str, source_kind: str, item_count: int = 0) -> "DirectorySnapshot":
        return cls(
            version=version, effective_date=effective_date, source_kind=source_kind,
            fetched_at=datetime.now(timezone.utc).isoformat(), item_count=item_count,
        )

    def to_dict(self) -> dict:
        return {
            "version": self.version, "effective_date": self.effective_date,
            "fetched_at": self.fetched_at, "source_kind": self.source_kind,
            "item_count": self.item_count,
        }


class CatalogSource(Protocol):
    """取数源协议：fetch → list[CatalogEntry] + 版本快照；describe 描述来源。"""

    def fetch(self) -> list[CatalogEntry]: ...

    def snapshot(self) -> DirectorySnapshot: ...

    def describe(self) -> str: ...


#: CatalogEntry 的全字段（归一契约）
REQUIRED_FIELDS = (
    "object_type", "code", "name", "parent_code", "status",
    "org_level", "area_code", "version", "effective_date", "raw_line",
)


def require_fields(record: dict, fields=REQUIRED_FIELDS, source: str = "") -> None:
    """缺列预检：任何字段缺失显式报「缺列」错误码，指出缺哪列。

    ``parent_code`` / ``org_level`` / ``area_code`` 允许为 None（可选字段），
    但键必须存在；其余字段键与值都必须齐备。
    """
    nullable = {"parent_code", "org_level", "area_code"}
    missing = [
        field for field in fields
        if field not in record or (field not in nullable and (record[field] is None or record[field] == ""))
    ]
    if missing:
        raise AdapterError(
            code=ErrorCodes.MISSING_COLUMN,
            message=f"缺列：{missing}（来源 {source or '未知'}）",
            failed_layer="取数层",
        )
