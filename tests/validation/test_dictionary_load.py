"""Task 10：外置字典表 since 增量装载（正常 / 空增量 / 凭据缺失）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.validation.dictionary import DictionaryStore, DictionaryUnavailable  # noqa: E402


def test_正常增量合并与版本更新():
    store = DictionaryStore()
    store.seed(["H33010600012"], version="v1")
    result = store.load_incremental(
        lambda since: ("v2", [DictEntryStub("H33010600013")]), now_ms=12.0
    )
    assert not result.empty_increment
    assert result.item_count == 1
    assert result.version == "v2"
    assert "H33010600013" in store.codes
    assert store.last_load.elapsed_ms == 12.0


def test_空增量保留旧版本():
    store = DictionaryStore()
    store.seed(["H33010600012"], version="v1")
    result = store.load_incremental(lambda since: ("v9", []))
    assert result.empty_increment
    assert store.version == "v1"  # 空增量不推进版本
    assert "H33010600012" in store.codes


def test_since参数取本地版本():
    store = DictionaryStore()
    store.seed([], version="v7")
    seen = {}
    def loader(since):
        seen["since"] = since
        return ("v8", [])
    store.load_incremental(loader)
    assert seen["since"] == "v7"


def test_凭据缺失装载失败显式不可用():
    store = DictionaryStore()
    def loader(since):
        raise RuntimeError("CODE_DICT_TOKEN 未配置")
    with pytest.raises(DictionaryUnavailable):
        store.load_incremental(loader)
    assert not store.available
    assert store.lookup("H33010600012") == "字典层未校验"


class DictEntryStub:
    def __init__(self, code):
        self.code = code
        self.name = code
