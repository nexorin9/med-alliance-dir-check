"""金标准夹具加载自检（Task 4）：60 例、负样本占比 ≥ 50%、六字段齐全。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

GOLD_DIR = Path(__file__).resolve().parent
REQUIRED_FIELDS = {"case_id", "input", "expected_verdict", "expected_basis", "is_negative", "source"}


def load_all() -> list[dict]:
    files = sorted(GOLD_DIR.glob("*.json"))
    return [json.loads(path.read_text(encoding="utf-8")) for path in files]


CASES = load_all()


def test_金标准恰好60例():
    assert len(CASES) == 60, f"金标准应 60 例，实际 {len(CASES)}"


def test_六字段齐全():
    for case in CASES:
        assert REQUIRED_FIELDS <= set(case), f"{case.get('case_id')} 缺字段: {REQUIRED_FIELDS - set(case)}"


def test_负样本占比至少一半():
    negatives = sum(1 for case in CASES if case["is_negative"])
    assert negatives >= 30, f"负样本应 ≥ 30（占比 ≥ 50%），实际 {negatives}"
    assert negatives / len(CASES) >= 0.5


def test_正例30负例30():
    assert sum(1 for c in CASES if not c["is_negative"]) == 30
    assert sum(1 for c in CASES if c["is_negative"]) == 30


def test_负样本五类覆盖():
    verdicts = {c["expected_verdict"] for c in CASES if c["is_negative"]}
    # 结构非法 / 字典缺失 / 区划错位(业务层) / 引用缺失(业务层) / 字段缺失口径冲突(待人工判定)
    assert "结构层" in verdicts
    assert "字典层" in verdicts
    assert "业务层" in verdicts
    assert "待人工判定" in verdicts


def test_case_id唯一且input含entry():
    ids = [c["case_id"] for c in CASES]
    assert len(ids) == len(set(ids)), "case_id 必须唯一"
    for case in CASES:
        assert "entry" in case["input"]
        assert case["input"]["entry"]["raw_line"] > 0, "每条样例必须可回指报文行号"


def test_source标注人角色非空():
    for case in CASES:
        assert "标注" in case["source"] or "人工" in case["source"]


def test_gold与stress物理分开():
    stress_dir = GOLD_DIR.parent / "stress"
    assert not any(f.suffix == ".jsonl" for f in GOLD_DIR.iterdir()), "金标准目录不应含生成数据"
    assert "gold" not in str(stress_dir.resolve()) or stress_dir != GOLD_DIR
