"""码位切分（结构层 R1 / R2 / R3）。

依据：医保发〔2019〕55号附件 —— 定点医疗机构 / 医师 / 护士 / 药师 /
系统单位 / 系统工作人员代码结构。每条码按位段切分，非法时给出
「错在第几位 / 期望 / 实际」三要素，而不是只报一句「格式错」。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = [
    "ORG_CODE_PATTERN",
    "ORG_CODE_LENGTH",
    "ORG_CODE_PREFIX",
    "OrgCodeParts",
    "OrgCodeFormatError",
    "split_org_code",
    "describe_org_code_error",
    "PRACTITIONER_PATTERNS",
    "PRACTITIONER_KINDS",
    "PractitionerParts",
    "CodeFormatError",
    "split_practitioner_code",
    "describe_practitioner_error",
    "SYSTEM_UNIT_CATEGORY_POSITION",
    "category_segment",
]

#: 机构码正则（结构层 R1）：H + 6 位行政区划 + 5 位顺序码
ORG_CODE_PATTERN = re.compile(r"^H\d{11}$")
ORG_CODE_LENGTH = 12
ORG_CODE_PREFIX = "H"
_AREA_LENGTH = 6
_SEQUENCE_LENGTH = 5


@dataclass(frozen=True)
class OrgCodeParts:
    """机构码的三个位段。"""

    prefix: str
    area_code: str
    sequence: str

    @property
    def full(self) -> str:
        return f"{self.prefix}{self.area_code}{self.sequence}"


class OrgCodeFormatError(ValueError):
    """机构码不符合 12 位结构（带错误位定位）。"""

    def __init__(self, message: str, position: int, expected: str, actual: str) -> None:
        super().__init__(message)
        self.position = position
        self.expected = expected
        self.actual = actual


def split_org_code(code: str) -> OrgCodeParts:
    """把 12 位机构码切成 前缀 / 行政区划 / 顺序码。"""
    raw = (code or "").strip()
    if not raw:
        raise OrgCodeFormatError("机构码为空", 1, "12 位机构码（首位为 H）", "（空）")
    if raw[0] != ORG_CODE_PREFIX:
        raise OrgCodeFormatError(
            f"机构码首位不是 {ORG_CODE_PREFIX}", 1, f"字母 {ORG_CODE_PREFIX}",
            raw[0] if raw else "（空）",
        )
    if len(raw) != ORG_CODE_LENGTH:
        raise OrgCodeFormatError(
            f"机构码长度应为 {ORG_CODE_LENGTH} 位，实际 {len(raw)} 位",
            min(len(raw) + 1, ORG_CODE_LENGTH), f"{ORG_CODE_LENGTH} 位", f"{len(raw)} 位",
        )
    for index, char in enumerate(raw[1:], start=2):
        if not char.isascii() or not char.isdigit():
            raise OrgCodeFormatError(
                f"机构码第 {index} 位不是数字", index, "数字 0-9", char,
            )
    return OrgCodeParts(
        prefix=raw[0],
        area_code=raw[1 : 1 + _AREA_LENGTH],
        sequence=raw[1 + _AREA_LENGTH :],
    )


def describe_org_code_error(code: str) -> OrgCodeFormatError | None:
    """给出机构码的结构层错误描述；合法返回 ``None``。"""
    try:
        split_org_code(code)
    except OrgCodeFormatError as exc:
        return exc
    return None


# ---- 人员码（R2 / R3）----------------------------------------------------

#: 前缀 → 人别（医保发〔2019〕55号附件 第二/三/五条）
PRACTITIONER_KINDS: dict[str, str] = {
    "D": "医师",
    "N": "护士",
    "Y": "药师",
}

#: 医师 / 护士 / 药师码：前缀 + 6 位行政区划 + 6 位顺序码 = 13 位
PRACTITIONER_PATTERNS: dict[str, re.Pattern[str]] = {
    prefix: re.compile(rf"^{prefix}\d{{12}}$") for prefix in PRACTITIONER_KINDS
}

#: 系统单位码（S，12 位：S + 6 区划 + 2 类别码 + 3 顺序码）与系统工作人员码
#: （E，13 位：E + 6 区划 + 2 类别码 + 4 顺序码）的类别码段位置（从 1 计，第 8-9 位）
SYSTEM_UNIT_CATEGORY_POSITION = (8, 9)
SYSTEM_UNIT_PATTERN = re.compile(r"^S\d{11}$")
SYSTEM_WORKER_PATTERN = re.compile(r"^E\d{12}$")


@dataclass(frozen=True)
class PractitionerParts:
    """人员码 / 系统单位码的位段。"""

    prefix: str
    area_code: str
    category: str  # 仅 S/E 码有，其余为空串
    sequence: str
    kind: str  # 医师 / 护士 / 药师 / 系统单位 / 系统工作人员

    @property
    def full(self) -> str:
        return self.prefix + self.area_code + self.category + self.sequence


class CodeFormatError(ValueError):
    """人员码 / 系统码不符合位段结构（带错误位定位）。"""

    def __init__(self, message: str, position: int, expected: str, actual: str) -> None:
        super().__init__(message)
        self.position = position
        self.expected = expected
        self.actual = actual


def _common_code_errors(raw: str, expected_len: int, first: str) -> CodeFormatError | None:
    """三类通用结构错误：空 / 前缀错 / 长度错 / 含非数字。"""
    if not raw:
        return CodeFormatError("码为空", 1, f"{expected_len} 位码（首位为 {first}）", "（空）")
    if raw[0] != first:
        if first in PRACTITIONER_KINDS:
            msg = f"人员码首位应为 {first}（{PRACTITIONER_KINDS[first]}）"
        else:
            msg = f"码首位应为 {first}"
        return CodeFormatError(msg, 1, f"字母 {first}", raw[0])
    if len(raw) != expected_len:
        return CodeFormatError(
            f"码长度应为 {expected_len} 位，实际 {len(raw)} 位",
            min(len(raw) + 1, expected_len), f"{expected_len} 位", f"{len(raw)} 位",
        )
    return None


def split_practitioner_code(code: str) -> PractitionerParts:
    """切分人员码（D/N/Y）、系统单位码（S）或系统工作人员码（E）。

    本函数只判**位段与字符集**，不判类别码是否落在字典内——类别码字典
    单独由 ``category_segment`` 提取后交给外置字典判定，字典不可用时降级。
    """
    raw = (code or "").strip()
    if not raw:
        raise CodeFormatError("码为空", 1, "前缀 + 数字位段", "（空）")

    prefix = raw[0]
    if prefix in PRACTITIONER_PATTERNS:  # D / N / Y，13 位
        error = _common_code_errors(raw, 13, prefix)
        if error:
            raise error
        for index, char in enumerate(raw[1:], start=2):
            if not char.isascii() or not char.isdigit():
                raise CodeFormatError(
                    f"第 {index} 位不是数字", index, "数字 0-9", char,
                )
        return PractitionerParts(
            prefix=prefix, area_code=raw[1:7], category="", sequence=raw[7:13],
            kind=PRACTITIONER_KINDS[prefix],
        )

    if prefix == "S":  # 系统单位码，12 位：S + 6 + 2 + 3
        error = _common_code_errors(raw, 12, "S")
        if error:
            raise error
        for index, char in enumerate(raw[1:], start=2):
            if not char.isascii() or not char.isdigit():
                raise CodeFormatError(f"第 {index} 位不是数字", index, "数字 0-9", char)
        return PractitionerParts(
            prefix="S", area_code=raw[1:7], category=raw[7:9], sequence=raw[9:12],
            kind="系统单位",
        )

    if prefix == "E":  # 系统工作人员码，13 位：E + 6 + 2 + 4
        error = _common_code_errors(raw, 13, "E")
        if error:
            raise error
        for index, char in enumerate(raw[1:], start=2):
            if not char.isascii() or not char.isdigit():
                raise CodeFormatError(f"第 {index} 位不是数字", index, "数字 0-9", char)
        return PractitionerParts(
            prefix="E", area_code=raw[1:7], category=raw[7:9], sequence=raw[9:13],
            kind="系统工作人员",
        )

    raise CodeFormatError(
        f"码首位「{prefix}」不是已知人别前缀", 1, "D / N / Y / S / E 之一", prefix,
    )


def describe_practitioner_error(code: str) -> CodeFormatError | None:
    """给出人员码 / 系统码的结构错误；合法返回 ``None``。"""
    try:
        split_practitioner_code(code)
    except CodeFormatError as exc:
        return exc
    return None


def category_segment(code: str) -> str | None:
    """取 S / E 码的机构类别码段（第 8-9 位）；非 S/E 码返回 ``None``。"""
    raw = (code or "").strip()
    if not raw or raw[0] not in ("S", "E"):
        return None
    try:
        return split_practitioner_code(raw).category or None
    except CodeFormatError:
        return None
