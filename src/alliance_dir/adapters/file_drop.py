"""目录文件投递目录（Task 20）：xlsx / csv / GB18030 / 合并单元格。

扫描投递目录中的导出件，归一为 CatalogEntry 并保留 raw_line；失败路径：
缺列 / 多表头识别不出 / 空值脏行 / 编码探测不到。解析错误按行号回指，
不吞字符。复用 catalog.loader 的解析能力，在外层加统一错误码。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..catalog.entities import CatalogEntry
from ..catalog.loader import LoadIssue, load_catalog
from .base import AdapterError, DirectorySnapshot, ErrorCodes

__all__ = ["FileDropSource"]


@dataclass
class FileDropSource:
    """目录文件投递取数源（只读扫描）。"""

    directory: str | Path

    def describe(self) -> str:
        return "目录文件投递"

    def fetch(self) -> list[CatalogEntry]:
        result = load_catalog(self.directory)
        issues: list[LoadIssue] = result.issues
        # 编码探测失败 / 多表头识别不出 → 显式错误码
        for issue in issues:
            if "编码探测失败" in issue.reason:
                raise AdapterError(ErrorCodes.ENCODING_ERROR, issue.reason, "取数层")
            if "未识别到表头" in issue.reason:
                raise AdapterError(ErrorCodes.MALFORMED_MESSAGE, issue.reason, "取数层")
            if "缺列" in issue.reason or "缺" in issue.reason and "字段" in issue.reason:
                raise AdapterError(ErrorCodes.MISSING_COLUMN, issue.reason, "取数层")
        if not result.entries and issues:
            raise AdapterError(ErrorCodes.MALFORMED_MESSAGE, "投递目录无可解析条目", "取数层")
        return result.entries

    def snapshot(self) -> DirectorySnapshot:
        files = sorted(
            p.name for p in Path(self.directory).iterdir()
            if p.is_file() and p.suffix.lower() in (".xlsx", ".csv")
        ) if Path(self.directory).is_dir() else []
        return DirectorySnapshot.now("file-drop", "unknown", "file_drop", len(files))
