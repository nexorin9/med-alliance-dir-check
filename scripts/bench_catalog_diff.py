"""Task 43：惊艳点 benchmark（人工逐行比对基线 vs 本产品）。

同一份 2000 条合成目录（tests/stress/，固定种子 20261122）上：

1. 本产品耗时：实测取数归一 + 三层校验 + 顺序码冲突判定的端到端墙钟时间；
2. 差异召回率 / 误报数：以合成数据的 ``anomaly_kind`` 为标注，正常码之外的
   五类异常应被判出，正常码不应被误报；
3. 人工基线：**估算，不是实测**。按每行 12 秒的逐行比对口径推算（口径见报告），
   明确标注 ``is_measured=false``，不冒充人工实测数据。

产出 reports/bench-catalog-diff.json，供 README「输出样例」引用。

用法::

    PYTHONPATH=src python3 scripts/bench_catalog_diff.py
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from alliance_dir.catalog.entities import ObjectType  # noqa: E402
from alliance_dir.validation.business import validate_sequence_unique  # noqa: E402
from alliance_dir.validation.dictionary import DictionaryStore  # noqa: E402
from alliance_dir.validation.engine import JudgeContext, entry_from_dict, judge_entry  # noqa: E402

DATASET = ("synth_local.jsonl", "synth_region.jsonl")
MANUAL_SECONDS_PER_ROW = 12
MANUAL_BASIS = (
    "人工估算法：每行打开两份 Excel 并定位行号约 3 秒，逐位核对 12 位机构码约 6 秒，"
    "抄录差异与条款依据约 3 秒，合计 12 秒/行。此为估算口径，不是人工实测耗时。"
)
PRODUCT_SECONDS_MAX = 90.0
RECALL_MIN = 0.85
FALSE_POSITIVES_MAX = 0


def load_dataset() -> tuple[list[object], list[dict]]:
    """读 2000 条固定种子压力集，返回 (条目, 原始标注行)。"""
    raw: list[dict] = []
    for name in DATASET:
        for line in (ROOT / "tests" / "stress" / name).read_text(encoding="utf-8").splitlines():
            raw.append(json.loads(line))
    entries = [entry_from_dict(row) for row in raw]
    return entries, raw


def dataset_sha256() -> str:
    digest = hashlib.sha256()
    for name in DATASET:
        digest.update((ROOT / "tests" / "stress" / name).read_bytes())
    return digest.hexdigest()


def build_context(entries: list[object], raw: list[dict]) -> JudgeContext:
    """字典种子排除注入的字典外号段，否则字典层负例会被当作命中。"""
    store = DictionaryStore()
    store.seed(
        [
            entry.code
            for entry, row in zip(entries, raw)
            if entry.object_type is ObjectType.ORG and row["anomaly_kind"] != "dict_missing"
        ],
        version="bench-synth",
    )
    return JudgeContext(
        dictionary=store,
        known_parents={entry.code for entry in entries},
        parent_status={},
        dictionary_available=True,
    )


def run() -> dict:
    start = time.perf_counter()
    entries, raw = load_dataset()
    ctx = build_context(entries, raw)

    # R6 是跨条目规则：先找同区划顺序码冲突，再并入单条判定
    conflict_codes = {verdict.code for verdict in validate_sequence_unique(entries)}
    flagged: dict[str, bool] = {}
    for entry in entries:
        verdicts = judge_entry(entry, ctx)
        flagged[entry.code] = bool(verdicts) or entry.code in conflict_codes
    elapsed = time.perf_counter() - start

    tp = fp = fn = tn = 0
    for entry, row in zip(entries, raw):
        expected_flag = row["anomaly_kind"] != "normal"
        predicted_flag = flagged[entry.code]
        if expected_flag and predicted_flag:
            tp += 1
        elif expected_flag:
            fn += 1
        elif predicted_flag:
            fp += 1
        else:
            tn += 1

    total = len(entries)
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    manual_seconds = total * MANUAL_SECONDS_PER_ROW

    report = {
        "dataset": "tests/stress/synth_local.jsonl + synth_region.jsonl",
        "dataset_sha256": dataset_sha256(),
        "seed": 20261122,
        "input_count": total,
        # 四个核心数字（README 直接引用这四个）
        "manual_baseline_seconds": manual_seconds,
        "product_seconds": round(elapsed, 4),
        "recall": round(recall, 4),
        "false_positives": fp,
        # 可复核细节
        "manual_baseline_hours": round(manual_seconds / 3600, 2),
        "manual_seconds_per_row": MANUAL_SECONDS_PER_ROW,
        "manual_basis": MANUAL_BASIS,
        "manual_is_measured": False,
        "product_is_measured": True,
        "product_avg_ms_per_entry": round(elapsed / total * 1000, 4),
        "precision": round(precision, 4),
        "tp": tp,
        "fn": fn,
        "tn": tn,
        "thresholds": {
            "product_seconds_max": PRODUCT_SECONDS_MAX,
            "recall_min": RECALL_MIN,
            "false_positives_max": FALSE_POSITIVES_MAX,
        },
    }
    report["pass"] = (
        report["product_seconds"] <= PRODUCT_SECONDS_MAX
        and report["recall"] >= RECALL_MIN
        and report["false_positives"] <= FALSE_POSITIVES_MAX
    )
    return report


def main() -> int:
    report = run()
    target = ROOT / "reports" / "bench-catalog-diff.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("目录逐行比对 benchmark · 2000 条")
    print(f"  人工基线（估算） {report['manual_baseline_seconds']} 秒 / {report['manual_baseline_hours']} 小时")
    print(f"  本产品耗时（实测） {report['product_seconds']} 秒")
    print(f"  差异召回率       {report['recall']:.3f}")
    print(f"  误报数           {report['false_positives']}")
    print(f"  混淆明细         TP={report['tp']} FN={report['fn']} TN={report['tn']}")
    print(f"  报告             {target.relative_to(ROOT)}")
    print(f"  结论             {'达标' if report['pass'] else '未达标'}")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
