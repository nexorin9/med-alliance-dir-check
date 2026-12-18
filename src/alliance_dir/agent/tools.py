"""8 件受控目录工具（Task 27）。

每件工具只调用 adapters 与 validation 层已有能力，不重复实现业务规则；
工具不得直接写 SQLite（台账写入只走 workflow 层）。入参出参与 spec.md §2
字段规范一致，由 @tool 装饰器从签名生成 JSON Schema。
"""

from __future__ import annotations

from .contracts import tool

__all__ = [
    "TOOL_NAMES", "fetch_region_directory", "fetch_local_directory", "lookup_code_dict",
    "check_structure", "check_dictionary", "check_business", "find_ambiguity_conflicts",
    "submit_structured_conclusion",
]

TOOL_NAMES = (
    "fetch_region_directory", "fetch_local_directory", "lookup_code_dict",
    "check_structure", "check_dictionary", "check_business", "find_ambiguity_conflicts",
    "submit_structured_conclusion",
)


@tool("读取区域平台三方目录（机构/科室/人员）")
def fetch_region_directory(source_kind: str = "org") -> list[dict]:
    """取区域目录：调用 region_api adapter（真实 HTTP，凭据从环境变量）。"""
    from ..adapters.region_api import RegionApiSource
    from ..config import load_settings

    settings = load_settings()
    source = RegionApiSource(settings.region_platform_base_url, settings.region_platform_token)
    return [entry.to_dict() for entry in source.fetch()]


@tool("读取本院目录（HIS 只读视图或文件投递）")
def fetch_local_directory(sample_path: str) -> list[dict]:
    """取本院目录：调用 file_drop adapter，归一为 CatalogEntry 字段。"""
    from ..adapters.file_drop import FileDropSource

    return [entry.to_dict() for entry in FileDropSource(sample_path).fetch()]


@tool("查询官方编码字典（外置可更新）")
def lookup_code_dict(code: str, dictionary_version: str = "local") -> dict:
    """查字典：调用 dictionary 层存在性判定，不硬编码字典表。"""
    from ..validation.dictionary import DictionaryStore

    store = DictionaryStore()
    return {"code": code, "version": dictionary_version, "status": store.lookup(code)}


@tool("结构层校验（码位/字符集/区划段）")
def check_structure(code: str, object_type: str) -> dict:
    """结构层：调用 validation.structure 已有规则，不重复实现。"""
    from ..catalog.entities import CatalogEntry, ObjectType, Status
    from ..validation.structure import validate_entry_structure

    entry = CatalogEntry(object_type=ObjectType(object_type), code=code, name="校验", status=Status.ACTIVE)
    verdicts = validate_entry_structure(entry)
    return {"verdicts": [v.as_export_row() for v in verdicts]}


@tool("字典层校验（码存在性/不可用降级）")
def check_dictionary(code: str, dictionary_codes: list[str]) -> dict:
    """字典层：调用 dictionary 层存在性判定。"""
    from ..validation.dictionary import DictionaryStore

    store = DictionaryStore()
    store.seed(dictionary_codes, version="provided")
    return {"code": code, "status": store.lookup(code), "version": store.version}


@tool("业务层校验（区划一致/顺序码唯一/引用完整）")
def check_business(code: str, area_code: str) -> dict:
    """业务层：调用 validation.business 的 R5 算子。"""
    from ..catalog.entities import CatalogEntry, ObjectType, Status
    from ..validation.business import validate_area_consistency

    entry = CatalogEntry(
        object_type=ObjectType.ORG, code=code, name="校验", area_code=area_code, status=Status.ACTIVE,
    )
    _outcome, verdicts = validate_area_consistency(entry)
    return {"verdicts": [v.as_export_row() for v in verdicts]}


@tool("查歧义冲突（同名多码/同码多名）")
def find_ambiguity_conflicts(local_entries: list[dict], region_entries: list[dict]) -> list[dict]:
    """歧义：调用 catalog.diff 配对器，返回歧义清单（不进值不一致结论）。"""
    from ..catalog.diff import find_ambiguities
    from ..catalog.entities import CatalogEntry, ObjectType, Status
    from ..validation.engine import entry_from_dict

    def to_entries(items: list[dict]) -> list[CatalogEntry]:
        return [entry_from_dict(item) for item in items]

    ambiguities = find_ambiguities(to_entries(local_entries), to_entries(region_entries))
    return [{"kind": a.kind, "key": a.key, "raw_lines": list(a.raw_lines)} for a in ambiguities]


@tool("提交结构化结论（终答=整改单）")
def submit_structured_conclusion(verdicts: list[dict], raw_line: int = 0) -> dict:
    """终答：返回结构化差异单。本工具不写台账、不调外发接口（写回只走 workflow）。"""
    return {
        "final_answer": True,
        "verdict_count": len(verdicts),
        "raw_line": raw_line,
        "verdicts": verdicts,
    }
