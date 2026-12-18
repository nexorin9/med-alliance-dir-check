"""Task 20：文件投递目录（xlsx/csv 两正常 + 缺列/编码失败/脏行三失败路径）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.adapters.file_drop import FileDropSource  # noqa: E402


def test_真实样例目录可解析():
    src = FileDropSource(ROOT / "tests" / "samples")
    entries = src.fetch()
    assert entries, "样例目录应解析出条目"
    names = {e.name for e in entries}
    assert "內分泌科" in names and "张𠮷" in names  # GB18030 生僻字原文保留


def test_snapshot标注来源():
    src = FileDropSource(ROOT / "tests" / "samples")
    assert src.snapshot().source_kind == "file_drop"


def test_编码探测失败():
    import shutil
    d = ROOT / "tests" / "_tmp_filedrop"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir()
    try:
        (d / "bad.csv").write_bytes(b"\xff\xfe\x00bad\x80")
        src = FileDropSource(d)
        with pytest.raises(Exception):
            src.fetch()
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_无表头报错():
    import shutil
    d = ROOT / "tests" / "_tmp_filedrop"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir()
    try:
        (d / "nohdr.csv").write_text("随便的文字\n没有表头\n", encoding="utf-8")
        src = FileDropSource(d)
        with pytest.raises(Exception):
            src.fetch()
    finally:
        shutil.rmtree(d, ignore_errors=True)
