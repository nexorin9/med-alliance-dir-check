"""HIS 只读视图形态（Task 19）。

只读账号经 HIS_DB_DSN 读机构 / 科室 / 人员视图，归一为 CatalogEntry 并保留
原始行号。失败路径各有独立错误码：连不上 / 字段改名 / 编码非 UTF-8 / 无权限；
缺列先做列存在性预检；驱动缺失时该形态显式不可用，不静默改走其他路径。
"""

from __future__ import annotations

from dataclasses import dataclass

from ..catalog.entities import CatalogEntry, ObjectType, Status
from .base import AdapterError, DirectorySnapshot, ErrorCodes, require_fields

__all__ = ["DbViewSource", "normalize_db_row"]

VIEW_SQL = {
    "org": "SELECT org_code, org_name, area_code, org_level, status, version, effective_date FROM v_dir_org",
    "dept": "SELECT dept_code, dept_name, parent_code, status, version, effective_date FROM v_dir_dept",
    "practitioner": "SELECT prac_code, prac_name, parent_code, status, version, effective_date FROM v_dir_prac",
}


def normalize_db_row(raw: dict, object_type: str) -> CatalogEntry:
    """把数据库行归一为 CatalogEntry（列存在性预检在调用方完成）。"""
    code_key = {"org": "org_code", "dept": "dept_code", "practitioner": "prac_code"}[object_type]
    name_key = {"org": "org_name", "dept": "dept_name", "practitioner": "prac_name"}[object_type]
    record = {
        "object_type": object_type,
        "code": str(raw.get(code_key, "") or ""),
        "name": str(raw.get(name_key, "") or ""),
        "parent_code": (str(raw["parent_code"]) if raw.get("parent_code") else None),
        "status": str(raw.get("status", "active") or "active"),
        "org_level": (str(raw["org_level"]) if raw.get("org_level") else None),
        "area_code": (str(raw["area_code"]) if raw.get("area_code") else None),
        "version": str(raw.get("version", "") or ""),
        "effective_date": str(raw.get("effective_date", "") or ""),
        "raw_line": int(raw.get("raw_line", 0) or 0),
    }
    require_fields(record, source="HIS 只读视图")
    status = Status(record["status"]) if record["status"] in {s.value for s in Status} else Status.ACTIVE
    return CatalogEntry(
        object_type=ObjectType(object_type), code=record["code"], name=record["name"],
        parent_code=record["parent_code"], status=status,
        org_level=record["org_level"], area_code=record["area_code"],
        version=record["version"], effective_date=record["effective_date"],
        raw_line=record["raw_line"],
    )


@dataclass
class DbViewSource:
    """HIS 只读视图取数源。

    ``driver`` 是可注入的行查询函数 ``(sql) -> list[dict]``；产品代码用只读
    账号连接 HIS（连接串来自 HIS_DB_DSN），测试注入替身。驱动缺失时
    ``fetch`` 显式抛 SHAPE_UNAVAILABLE。
    """

    dsn: str = ""
    driver: object | None = None

    def describe(self) -> str:
        return "HIS 只读视图"

    def fetch(self) -> list[CatalogEntry]:
        if not self.driver:
            raise AdapterError(
                code=ErrorCodes.SHAPE_UNAVAILABLE,
                message="HIS 数据库驱动缺失或 HIS_DB_DSN 未配置，本取数形态显式不可用（不静默降级）",
                failed_layer="取数层",
            )
        entries: list[CatalogEntry] = []
        for object_type, sql in VIEW_SQL.items():
            try:
                rows = self.driver(sql)  # type: ignore[operator]
            except PermissionError as exc:
                raise AdapterError(ErrorCodes.PERMISSION_DENIED, f"只读账号无权限：{exc}", "取数层") from exc
            except TimeoutError as exc:
                raise AdapterError(ErrorCodes.TIMEOUT, f"连接超时：{exc}", "取数层", True) from exc
            except ConnectionError as exc:
                raise AdapterError(ErrorCodes.CONNECTION_FAILED, f"连不上 HIS：{exc}", "取数层", True) from exc
            except UnicodeDecodeError as exc:
                raise AdapterError(ErrorCodes.ENCODING_ERROR, f"编码非 UTF-8：{exc}", "取数层") from exc
            for index, raw in enumerate(rows, start=1):
                # 列存在性预检：先检查视图返回的列名是否齐备
                code_key = {"org": "org_code", "dept": "dept_code", "practitioner": "prac_code"}[object_type]
                if code_key not in raw:
                    raise AdapterError(
                        ErrorCodes.MISSING_COLUMN,
                        f"视图字段改名：缺列 {code_key}（{object_type} 视图）",
                        "取数层",
                    )
                row = dict(raw)
                row.setdefault("raw_line", index)
                entries.append(normalize_db_row(row, object_type))
        return entries

    def snapshot(self) -> DirectorySnapshot:
        return DirectorySnapshot.now("his-live", "unknown", "his_view", 0)
