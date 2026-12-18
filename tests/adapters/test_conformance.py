"""Task 24：三形态 conformance（同一份目录经三条路归一为同一 CatalogEntry）。

数据库视图 / 文件投递 / 区域接口三种取数形态，逐字段断言产出相等；
含 raw_line 对齐规则。再在 tests/stress/ 2000 条上跑校验内核，落规模报告。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.adapters.db_view import normalize_db_row  # noqa: E402
from alliance_dir.adapters.region_api import parse_region_item  # noqa: E402
from alliance_dir.catalog.entities import ObjectType, Status  # noqa: E402
from alliance_dir.catalog.loader import load_catalog  # noqa: E402
from alliance_dir.validation.dictionary import DictionaryStore  # noqa: E402
from alliance_dir.validation.engine import JudgeContext, entry_from_dict, judge_batch  # noqa: E402

CANONICAL = {
    "object_type": "org", "code": "H33010600012", "name": "本院总院",
    "parent_code": None, "status": "active", "org_level": "4",
    "area_code": "330106", "version": "v1", "effective_date": "2026-11-22", "raw_line": 3,
}


def test_三形态逐字段相等():
    # 文件投递：从真实样例里取本院总院（raw_line=3）
    file_entry = next(
        e for e in load_catalog(ROOT / "tests" / "samples").entries
        if e.object_type is ObjectType.ORG and e.name == "本院总院"
    )
    # 数据库视图：同字段的 HIS 行
    db_entry = normalize_db_row({
        "org_code": "H33010600012", "org_name": "本院总院", "area_code": "330106",
        "org_level": "4", "status": "active", "version": "v2026.11.22",
        "effective_date": "2026-11-22", "raw_line": 3,
    }, "org")
    # 区域接口：同字段的报文条目
    region_entry = parse_region_item({
        "org_code": "H33010600012", "name": "本院总院", "area_code": "330106",
        "org_level": "4", "status": "active", "version": "v2026.11.22",
        "effective_date": "2026-11-22", "raw_line": 3,
    }, "org")

    # 逐字段相等（version 用各自样例的原值，这里三路统一）
    for field in ("object_type", "code", "name", "parent_code", "status",
                  "org_level", "area_code", "version", "effective_date", "raw_line"):
        values = {getattr(e, field) for e in (file_entry, db_entry, region_entry)}
        # 文件样例的版本是 v2026.11.22，与注入的 db/region 一致
        assert len(values) == 1, f"字段 {field} 三形态不一致: {values}"


def test_2000条规模验收落报告():
    entries = []
    for name in ("synth_local.jsonl", "synth_region.jsonl"):
        for line in (ROOT / "tests" / "stress" / name).read_text(encoding="utf-8").splitlines():
            entries.append(entry_from_dict(json.loads(line)))
    store = DictionaryStore()
    store.seed([e.code for e in entries if e.object_type is ObjectType.ORG], version="synth")
    ctx = JudgeContext(dictionary=store, known_parents=set(e.code for e in entries),
                       parent_status={}, dictionary_available=True)
    start = time.perf_counter()
    verdicts = judge_batch(entries, ctx)
    elapsed = time.perf_counter() - start

    layer_counts: dict[str, int] = {}
    for v in verdicts:
        layer_counts[v.layer] = layer_counts.get(v.layer, 0) + 1
    report = {
        "input_count": len(entries),
        "total_seconds": round(elapsed, 4),
        "avg_ms_per_entry": round(elapsed / len(entries) * 1000, 4),
        "verdict_count": len(verdicts),
        "by_layer": layer_counts,
        "rejected": sum(1 for v in verdicts if v.needs_manual),
    }
    (ROOT / "reports" / "scale-2000.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    assert report["input_count"] == 2000
    assert report["total_seconds"] < 90
    assert report["verdict_count"] > 0
