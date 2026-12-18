"""运维与排障通道：``doctor`` / ``run-once``（后续版本补 ``export``）。

桌面窗口是给对接岗用的日常入口；本模块是给信息科排障用的通道——
一条命令就能看到「读进来多少条、判出多少条、整改单落在哪」。

命令结构沿用成熟 Agent CLI 的做法：``argparse`` 收参 → ``main`` 分派 →
单一职责子命令执行，不在入口里堆业务逻辑。
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path

from .catalog.loader import load_catalog
from .validation.business import AreaVerdictOutcome, validate_area_consistency
from .validation.structure import validate_entry_structure
from .validation.verdicts import Verdict, write_verdicts_csv

__all__ = ["parse_arguments", "main", "run_once", "doctor"]

#: 本产品读取的全部凭据位（只读名字，绝不打印值）
CREDENTIAL_SLOTS: tuple[str, ...] = (
    "REGION_PLATFORM_BASE_URL",
    "REGION_PLATFORM_TOKEN",
    "CODE_DICT_BASE_URL",
    "CODE_DICT_TOKEN",
    "HIS_DB_DSN",
    "MODEL_BASE_URL",
    "MODEL_API_KEY",
    "MODEL_NAME",
    "MODEL_TIMEOUT",
)

#: 运行期依赖
RUNTIME_DEPS: tuple[str, ...] = ("PySide6", "httpx", "pydantic", "openpyxl")


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """收参。子命令缺省时按 ``run-once`` 处理（对接岗只想看一眼差异）。"""
    parser = argparse.ArgumentParser(
        prog="alliance-dir",
        description="医联体目录逐条核查与整改系统 · 运维通道",
    )
    subparsers = parser.add_subparsers(dest="command")

    run_once_parser = subparsers.add_parser(
        "run-once", help="读目录导出件 → 跑校验 → 落整改单 CSV"
    )
    run_once_parser.add_argument(
        "--sample",
        default="tests/samples",
        help="目录导出件或投递目录（默认 tests/samples）",
    )
    run_once_parser.add_argument(
        "--out",
        default="out/verdicts.csv",
        help="整改单落盘路径（默认 out/verdicts.csv）",
    )

    subparsers.add_parser("doctor", help="检查运行环境、依赖与凭据位")

    args = parser.parse_args(argv)
    if not args.command:
        args = parser.parse_args(["run-once", *(argv or [])])
    return args


def run_once(sample: str | Path, out: str | Path) -> int:
    """一次目录核查：取数 → 结构层 → 业务层 → 落整改单。"""
    load_result = load_catalog(sample)

    verdicts: list[Verdict] = []
    undecidable: list[tuple[int, str]] = []
    for entry in load_result.entries:
        verdicts.extend(validate_entry_structure(entry))
        outcome, area_verdicts = validate_area_consistency(entry)
        verdicts.extend(area_verdicts)
        if outcome is AreaVerdictOutcome.UNDECIDABLE:
            undecidable.append((entry.raw_line, entry.code))

    target = write_verdicts_csv(out, verdicts)

    layer_counts: dict[str, int] = {}
    for verdict in verdicts:
        layer_counts[verdict.layer] = layer_counts.get(verdict.layer, 0) + 1
    layer_text = " · ".join(f"{layer} {count}" for layer, count in sorted(layer_counts.items()))

    print("目录核查 · 一次运行")
    print(f"  取数文件  {len(load_result.sources)} 个（{'、'.join(load_result.sources)}）")
    print(f"  读入条目  {len(load_result.entries)} 条")
    print(f"  判定结果  {len(verdicts)} 条（{layer_text or '无'}）")
    print(f"  未判定    {len(undecidable)} 行（缺登记地行政区划，无法判 R5）")
    print(f"  读取问题  {len(load_result.issues)} 处")
    print(f"  整改单    {target}")
    if verdicts:
        first = verdicts[0]
        print(
            f"首条判定  {first.layer} | {first.basis} | 报文第 {first.raw_line} 行 | {first.code}"
        )
        print(f"          {first.suggested_action}")
    else:
        print("首条判定  无差异（本轮导出件内未发现可判定的问题）")
    for issue in load_result.issues:
        print(f"  [读不到] {issue.source} 第 {issue.raw_line} 行：{issue.reason}")
    return 0


def doctor() -> int:
    """运行环境自检：依赖、凭据位、样例数据。"""
    print("医联体目录核查 · 环境自检")
    print(f"  Python    {sys.version.split()[0]}")
    missing = []
    for dep in RUNTIME_DEPS:
        found = importlib.util.find_spec(dep) is not None
        print(f"  依赖      {dep:<10} {'已安装' if found else '缺失'}")
        if not found:
            missing.append(dep)
    print("  凭据位（只显示是否配置，不显示取值）")
    unset = []
    for slot in CREDENTIAL_SLOTS:
        configured = bool(os.environ.get(slot))
        print(f"    {slot:<28} {'已配置' if configured else '未配置'}")
        if not configured:
            unset.append(slot)
    samples = Path("tests/samples")
    print(f"  样例目录  {samples} {'存在' if samples.exists() else '不存在'}")
    if missing:
        print(f"  结论      缺少依赖 {len(missing)} 项：pip install -r requirements.txt")
        return 1
    print("  结论      依赖齐备；凭据位未配置不影响本地核查（拉取区域目录与提交变更时才需要）")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_arguments(argv)
    if args.command == "doctor":
        return doctor()
    return run_once(args.sample, args.out)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
