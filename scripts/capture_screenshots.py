"""Task 44：真实运行截图采集（离屏 grab，不是设计稿）。

截图前先跑金标准混淆矩阵，三数不达标直接拒绝截图（不能截没跑通的界面）。
然后起真主窗口，灌入 tests/samples/ 真实形态导出件跑出的差异行，抓：

* main-full-1280.png / main-full-1024.png / main-full-768.png：三档宽度的满数据主屏
* state-empty.png：空态 + 下一步动作
* state-error.png：错态点名失败层
* state-loading.png：加载态骨架屏 + 顶部进度文案

用法::

    QT_QPA_PLATFORM=offscreen PYTHONPATH=src python3 scripts/capture_screenshots.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for path in (str(SRC), str(SCRIPTS)):
    if path not in sys.path:
        sys.path.insert(0, path)

from PySide6.QtWidgets import QApplication  # noqa: E402

from alliance_dir.ui import states, theme  # noqa: E402
from alliance_dir.ui.app import build_main_window  # noqa: E402
from alliance_dir.validation.confusion import matrix_from_gold  # noqa: E402
from render_skeleton_preview import build_rows  # noqa: E402

OUT_DIR = ROOT / "docs" / "screenshots"
PRECISION_MIN = 0.90
RECALL_MIN = 0.85
REJECTION_MAX = 0.15

STEPS = [
    {"index": 1, "tool": "取本院目录", "elapsed": "1.2s", "raw_line": 6},
    {"index": 2, "tool": "取区域目录", "elapsed": "0.9s", "raw_line": 7},
    {"index": 3, "tool": "结构层校验", "elapsed": "0.1s", "raw_line": 6},
    {"index": 4, "tool": "业务层校验", "elapsed": "0.1s", "error": "DICT_UNAVAILABLE",
     "retry": True, "raw_line": 7},
]


def assert_gold_green() -> None:
    """金标准三数不达标就拒绝截图。"""
    matrix = matrix_from_gold(ROOT / "tests" / "gold")
    rejection = matrix.rejection_rate / matrix.total if matrix.total else 1.0
    ok = (
        matrix.precision >= PRECISION_MIN
        and matrix.recall >= RECALL_MIN
        and rejection <= REJECTION_MAX
    )
    if not ok:
        raise SystemExit(
            f"金标准回归未绿：precision={matrix.precision:.3f} "
            f"recall={matrix.recall:.3f} 拒判率={rejection:.3f}，拒绝截图"
        )
    print(
        "金标准回归全绿：precision={:.3f} recall={:.3f} 拒判率={:.3f}，开始截图".format(
            matrix.precision, matrix.recall, rejection
        )
    )


def grab(window, name: str, app: QApplication) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    app.processEvents()
    target = OUT_DIR / name
    if not window.grab().save(str(target), "PNG"):
        raise SystemExit(f"截图保存失败：{target}")
    print(f"  已抓 {target.relative_to(ROOT)}")


def main() -> int:
    assert_gold_green()
    app = QApplication.instance() or QApplication(sys.argv)
    theme.apply_theme(app)

    rows = build_rows()
    if not rows:
        raise SystemExit("真实导出件没跑出差异行，拒绝用空数据冒充满数据主屏")

    window = build_main_window()
    window.set_rows(rows)
    window.set_metrics({"open": len(rows), "submitted": 2, "receipted": 1})
    window.set_steps(STEPS)
    window.set_status(
        f"本轮批次号 B20261122-01 · 目录版本 v2026-11-18 · 未闭环 {len(rows)} 条"
    )
    window.show()

    for width, name in (
        (1280, "main-full-1280.png"),
        (1024, "main-full-1024.png"),
        (768, "main-full-768.png"),
    ):
        window.resize(width, 760)
        grab(window, name, app)

    window.resize(1280, 760)
    window.set_state(states.STATE_READY)
    grab(window, "main-full-1280.png", app)  # 最终留下标准宽度的主屏图

    window.set_rows([])
    window.set_steps([])
    window.set_state(states.STATE_EMPTY)
    grab(window, "state-empty.png", app)

    window.set_rows(rows)
    window.set_steps(STEPS)
    window.set_error_kind("取数失败", "区域目录")
    grab(window, "state-error.png", app)

    window.set_rows([])
    window.set_loading_layer("区域目录")
    grab(window, "state-loading.png", app)

    window.close()
    print(f"截图完成，共 {len(list(OUT_DIR.glob('*.png')))} 张（含骨架阶段样张）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
