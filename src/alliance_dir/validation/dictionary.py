"""官方编码字典层（Task 10 / 11）。

字典表外置可更新，不硬编码（医保发〔2019〕55号；domain/dictionaries §5）。
支持 ``since`` 版本增量装载；字典服务不可用时**跳过字典层**并标记
「字典层未校验」，绝不把「查不到」当成「码非法」——拒判语义的字典层落点。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "DictEntry",
    "DictLoadResult",
    "DictionaryStore",
    "DictionaryUnavailable",
    "lookup_status",
]

BASIS = "domain/dictionaries/医保编码规则_ICD与药品.md §5（医保发〔2019〕55号）"
HIT = "命中"
MISSING = "字典层缺失"
UNVERIFIED = "字典层未校验"


@dataclass(frozen=True)
class DictEntry:
    """字典表一条。"""

    code: str
    name: str
    status: str = "active"
    version: str = ""
    effective_date: str = ""


@dataclass
class DictLoadResult:
    """一次增量装载的汇总（进步骤账）。"""

    version: str
    item_count: int
    elapsed_ms: float
    empty_increment: bool
    merged_codes: set[str] = field(default_factory=set)


class DictionaryUnavailable(RuntimeError):
    """字典服务不可用（凭据缺失 / 装载失败）。"""


class DictionaryStore:
    """外置字典表 + 版本增量合并。

    ``load_incremental`` 从一个「装载函数」取 ``(version, items)``，便于测试
    注入替身；产品代码传入的函数走真实 HTTP（region/dict adapter）。
    """

    def __init__(self) -> None:
        self._codes: set[str] = set()
        self._entries: dict[str, DictEntry] = {}
        self._version = ""
        self.available = True
        self.unverified_count = 0
        self.last_load: DictLoadResult | None = None

    @property
    def version(self) -> str:
        return self._version

    @property
    def codes(self) -> frozenset[str]:
        return frozenset(self._codes)

    def seed(self, codes: list[str] | set[str], version: str = "local") -> None:
        """用本地样例字典播种（测试夹具 / 离线场景）。"""
        self._codes = set(codes)
        self._entries = {code: DictEntry(code=code, name=code) for code in codes}
        self._version = version
        self.available = True

    def load_incremental(self, loader, *, now_ms: float = 0.0) -> DictLoadResult:
        """按 ``since=self._version`` 拉取增量并合并。

        ``loader(since) -> (version, items)``。装载失败（抛异常 / 凭据缺失）
        时置 ``available=False`` 并抛 :class:`DictionaryUnavailable`，由上层
        降级为「字典层未校验」。
        """
        try:
            version, items = loader(self._version)
        except Exception as exc:  # noqa: BLE001 - 装载失败统一降级
            self.available = False
            raise DictionaryUnavailable(f"字典服务不可用：{exc}") from exc
        empty = not items
        if not empty:
            for item in items:
                code = getattr(item, "code", None) or str(item)
                self._codes.add(code)
                if isinstance(item, DictEntry):
                    self._entries[code] = item
            # 空增量时保留旧版本；有增量时用服务返回的新版本
            self._version = version or self._version
        self.available = True
        self.last_load = DictLoadResult(
            version=self._version,
            item_count=len(items),
            elapsed_ms=now_ms,
            empty_increment=empty,
            merged_codes=set(self._codes),
        )
        return self.last_load

    def lookup(self, code: str) -> str:
        """码存在性判定：命中 / 字典层缺失 / 字典层未校验。"""
        if not self.available:
            self.unverified_count += 1
            return UNVERIFIED
        return HIT if code in self._codes else MISSING

    def snapshot(self) -> dict:
        """当前字典版本快照（供步骤账留痕）。"""
        return {
            "version": self._version,
            "code_count": len(self._codes),
            "available": self.available,
        }
