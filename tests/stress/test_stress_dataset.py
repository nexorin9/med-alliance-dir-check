"""Task 23：合成压力集（两文件各 1000 合计 2000 + 六类齐全 + 同种子字节一致）。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STRESS = ROOT / "tests" / "stress"


def _load(name):
    return [json.loads(line) for line in (STRESS / name).read_text(encoding="utf-8").splitlines()]


def test_两文件各1000合计2000():
    assert len(_load("synth_local.jsonl")) == 1000
    assert len(_load("synth_region.jsonl")) == 1000


def test_六类异常齐全():
    kinds = {e["anomaly_kind"] for e in _load("synth_local.jsonl") + _load("synth_region.jsonl")}
    assert kinds == {"normal", "structure_invalid", "dict_missing", "area_mismatch", "seq_conflict", "ref_missing"}


def test_正常码占比至少七成():
    entries = _load("synth_local.jsonl") + _load("synth_region.jsonl")
    normal = sum(1 for e in entries if e["anomaly_kind"] == "normal")
    assert normal / len(entries) >= 0.70


def test_同种子两次生成字节一致():
    before = (STRESS / "synth_local.jsonl").read_bytes()
    subprocess.run([sys.executable, str(ROOT / "scripts" / "gen_synth_directory.py")],
                   check=True, capture_output=True, cwd=ROOT)
    after = (STRESS / "synth_local.jsonl").read_bytes()
    assert before == after


def test_压力集与金标准物理分开():
    assert STRESS != ROOT / "tests" / "gold"
    assert not list((ROOT / "tests" / "gold").glob("*.jsonl"))
