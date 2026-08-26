"""冒烟测试：验证后端通道能连通 skynet debug console（真实或 mock）。

用法：
    python scripts/smoke_test.py --port 8000             # 连真实 skynet（默认 127.0.0.1）
    python scripts/smoke_test.py --port <mock端口>       # 连 mock（先跑 python -m tests.mock_console）
    python scripts/smoke_test.py --host <host> --port <port>
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skynet_mcp.backend import SkynetConsoleError, execute  # noqa: E402
from skynet_mcp.config import Config  # noqa: E402

SMOKE_COMMANDS = ["help", "list", "stat", "mem"]


def main() -> int:
    parser = argparse.ArgumentParser(description="skynet-mcp 冒烟测试")
    parser.add_argument("--host", default=None, help="skynet debug console 地址")
    parser.add_argument("--port", type=int, default=None, help="skynet debug console 端口")
    parser.add_argument("--timeout", type=float, default=None, help="读超时秒数")
    args = parser.parse_args()

    argv: list[str] = []
    if args.host:
        argv += ["--host", args.host]
    if args.port:
        argv += ["--port", str(args.port)]
    if args.timeout:
        argv += ["--timeout", str(args.timeout)]
    cfg = Config.from_args(argv)
    print(f"连接 skynet debug console: {cfg.endpoint} (timeout={cfg.timeout}s)")

    failed = 0
    for cmd in SMOKE_COMMANDS:
        try:
            r = execute(cfg, cmd)
            print(f"\n[{cmd}] ok={r.ok}")
            print(r.output or "(空输出)")
            if not r.ok:
                failed += 1
        except SkynetConsoleError as exc:
            print(f"\n[{cmd}] ERROR: {exc}")
            failed += 1

    print("\n" + ("=" * 40))
    if failed == 0:
        print("SMOKE TEST: PASSED")
        return 0
    print(f"SMOKE TEST: FAILED ({failed} 个命令失败)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
