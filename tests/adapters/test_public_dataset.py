"""Task 22：公开目录数据集（断网降级 + 字段映射 + 规模下限）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scripts.fetch_public_directory import offline_seed, parse_bundle  # noqa: E402


def test_断网种子不产空集():
    seed = offline_seed()
    assert sum(len(v) for v in seed.values()) >= 300


def test_fhir字段映射():
    bundle = {"entry": [{"resource": {
        "resourceType": "Organization",
        "identifier": [{"value": "H33010600012"}],
        "active": True,
        "partOf": {"reference": "Organization/parent"},
        "period": {"start": "2020-05-01"},
        "name": "示例机构",
    }}]}
    items = parse_bundle(bundle, "Organization")
    assert len(items) == 1
    assert items[0]["code"] == "H33010600012"
    assert items[0]["parent_code"] == "Organization/parent"
    assert items[0]["effective_date"] == "2020-05-01"


def test_报告含offline标记与条数():
    report = json.loads((ROOT / "reports" / "public-dataset.json").read_text(encoding="utf-8"))
    assert report["total"] >= 300
    assert "offline_fallback" in report
    assert report["counts"]["Organization"] >= 100
