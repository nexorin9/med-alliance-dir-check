"""行政区划段切分与比对算子。

依据：医保发〔2019〕55号附件 第一条第 2 部分，机构码中的 6 位行政区划码
按 GB/T 2260 拆为「省 2 位 + 市 2 位 + 县 2 位」。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "AreaParts", "AreaMismatch", "LEVEL_NAMES",
    "split_area", "compare_area", "city_segment", "county_segment", "compare_city",
]

#: 6 位区划码的三级名称
LEVEL_NAMES: tuple[str, str, str] = ("省", "市", "县")


@dataclass(frozen=True)
class AreaParts:
    """6 位行政区划码的三级位段。"""

    province: str
    city: str
    county: str

    @property
    def full(self) -> str:
        return f"{self.province}{self.city}{self.county}"


@dataclass(frozen=True)
class AreaMismatch:
    """两段区划码第一处不一致的位置。"""

    level: str
    left: str
    right: str
    left_full: str
    right_full: str

    def describe(self) -> str:
        return (
            f"{self.level}级不一致：机构码区划段「{self.left_full}」的{self.level}级为「{self.left}」，"
            f"登记地「{self.right_full}」的{self.level}级为「{self.right}」"
        )


def split_area(area_code: str) -> AreaParts:
    """把 6 位行政区划码切成省 / 市 / 县三段。"""
    raw = (area_code or "").strip()
    if len(raw) != 6 or not raw.isdigit():
        raise ValueError(f"行政区划码应为 6 位数字，实际为「{raw}」")
    return AreaParts(province=raw[0:2], city=raw[2:4], county=raw[4:6])


def compare_area(left: str, right: str) -> AreaMismatch | None:
    """逐级比对两段区划码，返回**第一处**不一致；完全一致返回 ``None``。"""
    left_parts = split_area(left)
    right_parts = split_area(right)
    for index, name in enumerate(LEVEL_NAMES):
        attr = ("province", "city", "county")[index]
        left_value = getattr(left_parts, attr)
        right_value = getattr(right_parts, attr)
        if left_value != right_value:
            return AreaMismatch(
                level=name,
                left=left_value,
                right=right_value,
                left_full=left_parts.full,
                right_full=right_parts.full,
            )
    return None


def city_segment(code: str) -> str:
    """取 6 位区划码的市级段（省 2 + 市 2）。"""
    parts = split_area(code)
    return parts.province + parts.city


def county_segment(code: str) -> str:
    """取 6 位区划码的县级段（末 2 位）。"""
    return split_area(code).county


def compare_city(left: str, right: str) -> bool:
    """两侧市级段是否一致（R5 只比市级，县级差另记提示）。"""
    return city_segment(left) == city_segment(right)
