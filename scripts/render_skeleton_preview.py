"""离屏渲染主屏骨架（真实运行，不是设计稿）。

把主屏骨架真正跑起来并离屏抓图，用来核对「令牌 → 布局 → 观感」是否成立：

1. ``skeleton-preview-main.png`` —— 灌入**真实目录导出件**跑出的差异行，
   主屏满数据的样子（差异表为主角 + 顶部数字块 + 右侧步骤轨迹）；
2. ``skeleton-preview-empty.png`` —— 空态（表头留着 + 空态文案 + 下一步动作）。

这是骨架阶段的实拍证据；产品主屏的四态截图（满数据 / 空 / 错 / 加载）由
收尾任务单独采集。

用法::

    QT_QPA_PLATFORM=offscreen python3 scripts/render_skeleton_preview.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from alliance_dir.catalog.loader import load_catalog  # noqa: E402
from alliance_dir.ui import states, theme  # noqa: E402
from alliance_dir.ui.app import build_main_window  # noqa: E402
from alliance_dir.ui.table_model import DiffRow  # noqa: E402
from alliance_dir.validation.business import validate_area_consistency  # noqa: E402
from alliance_dir.validation.structure import validate_entry_structure  # noqa: E402

OUT_DIR = PROJECT_ROOT / "docs" / "screenshots"


def build_rows() -> list[DiffRow]:
    """用真实导出件跑出差异行（骨架不接业务逻辑，但要有真数据可看）。"""
    load_result = load_catalog(PROJECT_ROOT / "tests" / "samples")
    names = {entry.code: entry.name for entry in load_result.entries}

    rows: list[DiffRow] = []
    for entry in load_result.entries:
        verdicts = list(validate_entry_structure(entry))
        _, area_verdicts = validate_area_consistency(entry)
        verdicts.extend(area_verdicts)
        for verdict in verdicts:
            rows.append(
                DiffRow(
                    layer=verdict.layer,
                    object_type=verdict.object_type,
                    code=verdict.code,
                    name=names.get(verdict.code, ""),
                    basis=verdict.basis,
                    raw_line=verdict.raw_line,
                    suggested_action=verdict.suggested_action,
                )
            )
    return rows


def grab(window, path: Path) -> None:
    app = QApplication.instance()
    assert app is not None
    app.processEvents()
    window.grab().save(str(path), "PNG")
    print(f"已渲染：{path.relative_to(PROJECT_ROOT)}")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)
    theme.apply_theme(app)

    rows = build_rows()
    if not rows:
        raise SystemExit("样例导出件没跑出差异行，无法渲染主屏骨架")

    window = build_main_window()
    window.resize(1280, 800)
    window.set_metrics({"open": len(rows), "submitted": 0, "receipted": 0})
    window.set_steps(
        [
            {"index": 1, "tool": "取本院目录", "elapsed": "1.2s"},
            {"index": 2, "tool": "取区域目录", "elapsed": "0.9s"},
            {"index": 3, "tool": "结构层校验", "elapsed": "0.1s"},
            {"index": 4, "tool": "业务层校验", "elapsed": "0.1s"},
        ]
    )
    window.set_rows(rows)
    window.set_status(
        "本轮批次号 B20261122-01 · 幂等键 9f2c… · 目录版本 v2026-11-18 · 未闭环 "
        f"{len(rows)} 条"
    )
    window.show()
    grab(window, OUT_DIR / "skeleton-preview-main.png")

    window.set_rows([])
    window.set_state(states.STATE_EMPTY)
    grab(window, OUT_DIR / "skeleton-preview-empty.png")

    window.set_state(states.STATE_ERROR, layer="官方编码字典")
    grab(window, OUT_DIR / "skeleton-preview-error.png")

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
