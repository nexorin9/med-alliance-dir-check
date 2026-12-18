"""Task 11：字典层码存在性判定（命中 / 未命中 / 不可用降级）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.validation.dictionary import DictionaryStore  # noqa: E402


def test_命中():
    store = DictionaryStore()
    store.seed(["H33010600012"], version="v1")
    assert store.lookup("H33010600012") == "命中"


def test_未命中为字典层缺失():
    store = DictionaryStore()
    store.seed(["H33010600012"], version="v1")
    assert store.lookup("H99999999999") == "字典层缺失"


def test_字典不可用不判非法():
    store = DictionaryStore()
    store.seed(["H33010600012"], version="v1")
    store.available = False
    result = store.lookup("H99999999999")
    assert result == "字典层未校验"
    assert "非法" not in result
    assert store.unverified_count == 1
