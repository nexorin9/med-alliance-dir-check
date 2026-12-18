"""``python -m alliance_dir`` 入口。

带子命令时转给运维通道（``run-once`` / ``doctor``）；不带子命令时，
在桌面窗口尚未随本版本提供之前，先跑一次样例核查，让命令有可核对的结果。
"""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
