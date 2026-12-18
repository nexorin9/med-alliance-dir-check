"""目录条目实体。

三种取数形态（HIS 只读视图 / 目录文件投递 / 区域平台目录接口）统一归一为
:class:`CatalogEntry`，这是后续 conformance 一致性测试成立的前提。

字段规范见 round 根 `spec.md` §2「最小数据格式与字段要求」。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum

__all__ = [
    "ObjectType",
    "Status",
    "OrgLevel",
    "CatalogEntry",
    "STATUS_FROM_ZH",
    "ORG_LEVEL_FROM_ZH",
]


class ObjectType(str, Enum):
    """目录对象三方标识。"""

    ORG = "org"
    DEPT = "dept"
    PRACTITIONER = "practitioner"


class Status(str, Enum):
    """启停位。"""

    ACTIVE = "active"
    INACTIVE = "inactive"
    REVOKED = "revoked"


class OrgLevel(str, Enum):
    """机构层级：1 省 / 2 市 / 3 县 / 4 机构。"""

    PROVINCE = "1"
    CITY = "2"
    COUNTY = "3"
    INSTITUTION = "4"


#: 院内导出件里常见的中文状态写法 → 内部枚举
STATUS_FROM_ZH: dict[str, Status] = {
    "有效": Status.ACTIVE,
    "正常": Status.ACTIVE,
    "在用": Status.ACTIVE,
    "启用": Status.ACTIVE,
    "停用": Status.INACTIVE,
    "暂停": Status.INACTIVE,
    "撤销": Status.REVOKED,
    "作废": Status.REVOKED,
}

#: 院内导出件里常见的中文层级写法 → 内部枚举
ORG_LEVEL_FROM_ZH: dict[str, OrgLevel] = {
    "1": OrgLevel.PROVINCE,
    "省": OrgLevel.PROVINCE,
    "省级": OrgLevel.PROVINCE,
    "2": OrgLevel.CITY,
    "市": OrgLevel.CITY,
    "市级": OrgLevel.CITY,
    "3": OrgLevel.COUNTY,
    "县": OrgLevel.COUNTY,
    "县级": OrgLevel.COUNTY,
    "4": OrgLevel.INSTITUTION,
    "机构": OrgLevel.INSTITUTION,
    "院级": OrgLevel.INSTITUTION,
}


@dataclass(frozen=True)
class CatalogEntry:
    """一条目录条目（机构 / 科室 / 人员三者之一）。

    ``raw_line`` 是该条目在原始报文中的行号，差异项靠它回指原文。
    """

    object_type: ObjectType
    code: str
    name: str
    parent_code: str | None = None
    status: Status = Status.ACTIVE
    org_level: OrgLevel | None = None
    area_code: str | None = None
    version: str = ""
    effective_date: str = ""
    raw_line: int = 0

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["object_type"] = self.object_type.value
        data["status"] = self.status.value
        data["org_level"] = self.org_level.value if self.org_level else None
        return data
