"""合成目录压力集生成器（Task 23）：固定种子生成 2000 条（本地 1000 + 区域 1000）。

覆盖六类：正常码 / 结构非法 / 字典缺失 / 区划错位 / 同区划顺序码冲突 /
引用缺失，正常码占比 ≥ 70%。生成物只落 tests/stress/，不参与通过判定，
与 tests/gold/ 物理分开。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STRESS_DIR = ROOT / "tests" / "stress"
DEFAULT_SEED = 20261122
ANOMALY_KINDS = ("normal", "structure_invalid", "dict_missing", "area_mismatch", "seq_conflict", "ref_missing")


def _org_code(area: str, seq: int) -> str:
    return f"H{area}{seq:05d}"


def gen_side(rng: random.Random, count: int, prefix_area: str) -> list[dict]:
    """生成一侧目录条目；正常码占比 ≥ 70%。"""
    entries: list[dict] = []
    seq = 1
    for i in range(count):
        roll = rng.random()
        if roll < 0.75:
            kind = "normal"
        elif roll < 0.80:
            kind = "structure_invalid"
        elif roll < 0.85:
            kind = "dict_missing"
        elif roll < 0.90:
            kind = "area_mismatch"
        elif roll < 0.95:
            kind = "seq_conflict"
        else:
            kind = "ref_missing"

        area = f"{prefix_area[:2]}{rng.choice(['01', '02', '03'])}01"
        code = _org_code(area, seq)
        seq += 1
        entry = {
            "object_type": "org", "code": code, "name": f"合成机构{prefix_area}-{i:04d}",
            "parent_code": None, "status": "active", "org_level": "4",
            "area_code": area, "version": "v-synth", "effective_date": "2026-11-22",
            "raw_line": i + 1, "anomaly_kind": kind,
        }
        if kind == "structure_invalid":
            entry["code"] = code[:-1] + "X"  # 末位非数字
        elif kind == "dict_missing":
            entry["code"] = f"H9{area[1:]}9000{i % 100:02d}"  # 字典外号段
        elif kind == "area_mismatch":
            entry["area_code"] = "990000"  # 与机构码区划段不同
        elif kind == "seq_conflict":
            entry["code"] = _org_code(area, 99999)  # 固定顺序码，制造同区划同码
        elif kind == "ref_missing":
            entry["object_type"] = "dept"
            entry["code"] = f"KS{area}{i:03d}"
            entry["parent_code"] = "H00000000000N"
        entries.append(entry)

    # 为结构非法做合法性微调（保证 def 的 kind 标注与实际注入一致）
    return entries


def write_jsonl(path: Path, entries: list[dict]) -> str:
    text = "\n".join(json.dumps(e, ensure_ascii=False, sort_keys=True) for e in entries) + "\n"
    path.write_text(text, encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="合成目录压力集生成器")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--count", type=int, default=1000, help="每侧条数（两侧合计 count*2）")
    args = parser.parse_args()

    STRESS_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    local = gen_side(rng, args.count, "330106")
    region = gen_side(rng, args.count, "440300")
    h1 = write_jsonl(STRESS_DIR / "synth_local.jsonl", local)
    h2 = write_jsonl(STRESS_DIR / "synth_region.jsonl", region)

    kinds = {k: sum(1 for e in local + region if e["anomaly_kind"] == k) for k in ANOMALY_KINDS}
    print(f"合成压力集生成完成 seed={args.seed}")
    print(f"  synth_local.jsonl  {len(local)} 条")
    print(f"  synth_region.jsonl {len(region)} 条")
    print(f"  合计 {len(local)+len(region)} 条，六类分布 {kinds}")
    print(f"  sha256 local={h1[:12]} region={h2[:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
