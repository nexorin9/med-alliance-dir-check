"""目录导出件读取。

院内目录导出件的现实形态（先于任何理想格式）：

* xlsx：两行表头 + 合并单元格（机构代码跨科室行合并）、空值行、缺列行；
* csv：编码可能是 GB18030，列名各院不一，夹杂空行与脏行。

本模块只做「读进来 → 归一为 :class:`CatalogEntry`」，并把每一处读不懂的
地方记成 :class:`LoadIssue`（带原始行号），**不静默丢行**。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path

from .entities import (
    ORG_LEVEL_FROM_ZH,
    STATUS_FROM_ZH,
    CatalogEntry,
    ObjectType,
    OrgLevel,
    Status,
)

__all__ = ["LoadIssue", "LoadResult", "load_catalog", "load_file", "SUPPORTED_SUFFIXES"]

#: 支持的导出件后缀
SUPPORTED_SUFFIXES: tuple[str, ...] = (".xlsx", ".csv")

#: 候选编码，按优先级尝试（院内导出件以 GB18030 为主）
_ENCODINGS: tuple[str, ...] = ("utf-8-sig", "gb18030", "utf-16")

#: 表头别名 → 内部字段
_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "org_code": (
        "医疗机构代码",
        "医疗机构编码",
        "定点医疗机构代码",
        "机构代码",
        "机构编码",
    ),
    "org_name": ("医疗机构名称", "医疗机构名", "机构名称", "机构名"),
    "dept_code": ("科室代码", "科室编码"),
    "dept_name": ("科室名称", "科室名"),
    "practitioner_code": ("人员代码", "人员编码", "医师代码", "职工代码"),
    "practitioner_name": ("人员姓名", "人员名称", "医师姓名", "职工姓名"),
    "parent_code": ("上级代码", "父级代码", "所属机构代码", "所属机构编码", "所属机构"),
    "area_code": ("行政区划代码", "行政区划编码", "区划代码", "行政区划"),
    "org_level": ("机构层级", "机构级别", "层级"),
    "status": ("状态", "启停状态", "使用状态"),
    "version": ("目录版本", "版本号", "版本"),
    "effective_date": ("生效日期", "生效时间", "启用日期"),
}

_HEADER_TO_FIELD: dict[str, str] = {
    alias: field_name for field_name, aliases in _FIELD_ALIASES.items() for alias in aliases
}


@dataclass
class LoadIssue:
    """读不出来 / 读不全的一行。"""

    source: str
    raw_line: int
    reason: str
    detail: str = ""


@dataclass
class LoadResult:
    """一次读取的结果。"""

    entries: list[CatalogEntry] = field(default_factory=list)
    issues: list[LoadIssue] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)

    def by_object_type(self, object_type: ObjectType) -> list[CatalogEntry]:
        return [entry for entry in self.entries if entry.object_type is object_type]


def _normalize_header(value: object) -> str:
    if value is None:
        return ""
    text = str(value).replace("　", " ").replace("*", "").strip()
    return "".join(text.split())


def _detect_header(grid: list[list[object]]) -> tuple[int, dict[int, str]]:
    """找表头行，返回 ``(行号, 列号 → 字段名)``。

    表头行 = 命中的字段别名最多的那一行（表头上方允许有合并的分组标题行）。
    """
    best_row, best_mapping, best_score = -1, {}, 0
    for index, row in enumerate(grid[:20]):
        mapping: dict[int, str] = {}
        used: set[str] = set()
        for column, cell in enumerate(row):
            field_name = _HEADER_TO_FIELD.get(_normalize_header(cell))
            if field_name and field_name not in used:
                mapping[column] = field_name
                used.add(field_name)
        if len(mapping) > best_score:
            best_row, best_mapping, best_score = index, mapping, len(mapping)
    if best_score < 3:
        return -1, {}
    return best_row, best_mapping


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def _expand_merged(worksheet) -> list[list[object]]:
    """把合并单元格的左上角值铺满整个合并区域。

    机构代码跨科室行合并是院内导出件的常见形态，铺开后每行都拿得到父级代码。
    """
    grid: list[list[object]] = [
        [cell.value for cell in row] for row in worksheet.iter_rows()
    ]
    for merged in worksheet.merged_cells.ranges:
        if merged.min_row - 1 >= len(grid):
            continue
        top_left = grid[merged.min_row - 1][merged.min_col - 1]
        if top_left is None:
            continue
        for row_index in range(merged.min_row - 1, min(merged.max_row, len(grid))):
            row = grid[row_index]
            for column_index in range(merged.min_col - 1, min(merged.max_col, len(row))):
                row[column_index] = top_left
    return grid


def _rows_from_xlsx(path: Path) -> list[tuple[int, dict[str, object]]]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, data_only=True)
    rows: list[tuple[int, dict[str, object]]] = []
    for worksheet in workbook.worksheets:
        grid = _expand_merged(worksheet)
        header_row, mapping = _detect_header(grid)
        if header_row < 0:
            continue
        for index in range(header_row + 1, len(grid)):
            record = {
                field_name: grid[index][column]
                for column, field_name in mapping.items()
                if column < len(grid[index])
            }
            rows.append((index + 1, record))
    return rows


def _decode_bytes(raw: bytes) -> tuple[str, str]:
    """探测编码，返回 ``(文本, 编码名)``；全部失败抛 :class:`UnicodeDecodeError`。"""
    for encoding in _ENCODINGS:
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("unknown", raw, 0, len(raw), "无法用 utf-8-sig / gb18030 / utf-16 解码")


def _rows_from_csv(path: Path) -> tuple[list[tuple[int, dict[str, object]]], str]:
    text, encoding = _decode_bytes(path.read_bytes())
    reader = csv.reader(text.splitlines())
    grid = [list(row) for row in reader]
    header_row, mapping = _detect_header(grid)
    if header_row < 0:
        return [], encoding
    rows: list[tuple[int, dict[str, object]]] = []
    for index in range(header_row + 1, len(grid)):
        record = {
            field_name: grid[index][column]
            for column, field_name in mapping.items()
            if column < len(grid[index])
        }
        rows.append((index + 1, record))
    return rows, encoding


def _build_entries(
    record: dict[str, object],
    raw_line: int,
    source: str,
    issues: list[LoadIssue],
) -> list[CatalogEntry]:
    """把一行原始记录变成 0 或 1 条目录条目；读不出来的行记成 issue。"""
    org_code = _cell_text(record.get("org_code"))
    org_name = _cell_text(record.get("org_name"))
    dept_code = _cell_text(record.get("dept_code"))
    dept_name = _cell_text(record.get("dept_name"))
    practitioner_code = _cell_text(record.get("practitioner_code"))
    practitioner_name = _cell_text(record.get("practitioner_name"))
    parent_code = _cell_text(record.get("parent_code"))
    area_code = _cell_text(record.get("area_code"))
    org_level_text = _cell_text(record.get("org_level"))
    status_text = _cell_text(record.get("status"))
    version = _cell_text(record.get("version"))
    effective_date = _cell_text(record.get("effective_date"))

    if not any((org_code, dept_code, practitioner_code)) and not org_name:
        has_content = any(
            (
                org_name,
                dept_name,
                practitioner_name,
                parent_code,
                area_code,
                org_level_text,
                status_text,
                version,
                effective_date,
            )
        )
        issues.append(
            LoadIssue(
                source=source,
                raw_line=raw_line,
                reason=(
                    "该行有内容但缺少可识别的目录标识，已跳过"
                    if has_content
                    else "空行，已跳过"
                ),
                detail=org_name or dept_name or practitioner_name,
            )
        )
        return []

    status = Status.ACTIVE
    if status_text:
        status = STATUS_FROM_ZH.get(status_text, Status.ACTIVE)
        if status_text not in STATUS_FROM_ZH:
            issues.append(
                LoadIssue(
                    source=source,
                    raw_line=raw_line,
                    reason=f"状态值「{status_text}」不在已知取值内，按有效处理",
                )
            )

    org_level: OrgLevel | None = None
    if org_level_text:
        org_level = ORG_LEVEL_FROM_ZH.get(org_level_text)
        if org_level is None:
            issues.append(
                LoadIssue(
                    source=source,
                    raw_line=raw_line,
                    reason=f"机构层级「{org_level_text}」不在已知取值内，层级留空",
                )
            )

    entries: list[CatalogEntry] = []

    # 机构行：机构代码 + 科室代码的导出行同时代表一条机构与一条科室，
    # 机构条目按机构代码去重，保留首次出现的报文行号。
    if org_code or org_name:
        if not org_code:
            issues.append(
                LoadIssue(
                    source=source,
                    raw_line=raw_line,
                    reason="机构行缺机构代码，已留给结构层出判定",
                    detail=org_name,
                )
            )
        entries.append(
            CatalogEntry(
                object_type=ObjectType.ORG,
                code=org_code,
                name=org_name,
                status=status,
                org_level=org_level,
                area_code=area_code or None,
                version=version,
                effective_date=effective_date,
                raw_line=raw_line,
            )
        )

    if practitioner_code:
        entries.append(
            CatalogEntry(
                object_type=ObjectType.PRACTITIONER,
                code=practitioner_code,
                name=practitioner_name,
                parent_code=parent_code or org_code or None,
                status=status,
                version=version,
                effective_date=effective_date,
                raw_line=raw_line,
            )
        )
        return entries

    if dept_code:
        entries.append(
            CatalogEntry(
                object_type=ObjectType.DEPT,
                code=dept_code,
                name=dept_name,
                parent_code=parent_code or org_code or None,
                status=status,
                version=version,
                effective_date=effective_date,
                raw_line=raw_line,
            )
        )

    return entries


def _dedupe_orgs(entries: list[CatalogEntry]) -> list[CatalogEntry]:
    """机构条目按机构代码去重。

    院内导出件常把同一个机构按科室行重复展开（机构代码跨行合并），
    这里只保留首次出现的报文行号，后续行若带来缺失字段则补进首次条目。
    """
    result: list[CatalogEntry] = []
    index_by_code: dict[str, int] = {}
    for entry in entries:
        if entry.object_type is not ObjectType.ORG:
            result.append(entry)
            continue
        key = entry.code or f"__missing_code_row_{entry.raw_line}"
        position = index_by_code.get(key)
        if position is None:
            index_by_code[key] = len(result)
            result.append(entry)
            continue
        first = result[position]
        result[position] = replace(
            first,
            name=first.name or entry.name,
            area_code=first.area_code or entry.area_code,
            org_level=first.org_level or entry.org_level,
            status=entry.status if first.status is Status.ACTIVE else first.status,
            version=first.version or entry.version,
            effective_date=first.effective_date or entry.effective_date,
        )
    return result


def load_file(path: str | Path) -> LoadResult:
    """读取单个导出件。"""
    target = Path(path)
    result = LoadResult(sources=[target.name])

    if target.suffix.lower() == ".xlsx":
        rows = _rows_from_xlsx(target)
    elif target.suffix.lower() == ".csv":
        try:
            rows, _encoding = _rows_from_csv(target)
        except UnicodeDecodeError:
            result.issues.append(
                LoadIssue(
                    source=target.name,
                    raw_line=0,
                    reason="编码探测失败：无法用 utf-8-sig / gb18030 / utf-16 解码该文件",
                )
            )
            return result
    else:
        result.issues.append(
            LoadIssue(
                source=target.name,
                raw_line=0,
                reason=f"不支持的文件类型 {target.suffix}，仅支持 {' / '.join(SUPPORTED_SUFFIXES)}",
            )
        )
        return result

    if not rows:
        result.issues.append(
            LoadIssue(source=target.name, raw_line=0, reason="未识别到表头行（至少需要 3 个可识别字段名）")
        )
        return result

    for raw_line, record in rows:
        result.entries.extend(_build_entries(record, raw_line, target.name, result.issues))
    result.entries = _dedupe_orgs(result.entries)
    return result


def load_catalog(path: str | Path) -> LoadResult:
    """读取一个导出件或一个投递目录下的全部导出件。"""
    target = Path(path)
    result = LoadResult()

    if target.is_dir():
        files = sorted(
            item
            for item in target.iterdir()
            if item.is_file() and item.suffix.lower() in SUPPORTED_SUFFIXES
        )
        if not files:
            result.issues.append(
                LoadIssue(source=target.name, raw_line=0, reason="投递目录下没有可识别的导出件")
            )
            return result
        for item in files:
            single = load_file(item)
            result.entries.extend(single.entries)
            result.issues.extend(single.issues)
            result.sources.append(single.sources[0])
        return result

    return load_file(target)
