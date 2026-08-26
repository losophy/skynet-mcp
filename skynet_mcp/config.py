"""配置：skynet debug console 的连接参数。

优先级：命令行参数 > 环境变量 > 默认值。
环境变量：
- SKYNET_CONSOLE_HOST（默认 127.0.0.1）
- SKYNET_CONSOLE_PORT（默认 8000）
- SKYNET_CONSOLE_TIMEOUT（默认 30 秒，读响应超时）
"""
from __future__ import annotations

import argparse
import os
from dataclasses import dataclass

ENV_HOST = "SKYNET_CONSOLE_HOST"
ENV_PORT = "SKYNET_CONSOLE_PORT"
ENV_TIMEOUT = "SKYNET_CONSOLE_TIMEOUT"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_TIMEOUT = 30.0


@dataclass(frozen=True)
class Config:
    """与 skynet debug console 通信所需的连接参数。"""

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    timeout: float = DEFAULT_TIMEOUT

    @classmethod
    def from_env(cls) -> "Config":
        host = os.getenv(ENV_HOST, DEFAULT_HOST)
        port = int(os.getenv(ENV_PORT, str(DEFAULT_PORT)))
        timeout = float(os.getenv(ENV_TIMEOUT, str(DEFAULT_TIMEOUT)))
        return cls(host=host, port=port, timeout=timeout)

    @classmethod
    def from_args(cls, argv: list[str] | None = None) -> "Config":
        parser = argparse.ArgumentParser(
            prog="skynet-mcp",
            description="skynet DebugConsole MCP 服务器",
        )
        parser.add_argument(
            "--host",
            default=None,
            help=f"skynet debug console 地址（默认取环境变量 {ENV_HOST} 或 {DEFAULT_HOST}）",
        )
        parser.add_argument(
            "--port",
            type=int,
            default=None,
            help=f"skynet debug console 端口（默认取环境变量 {ENV_PORT} 或 {DEFAULT_PORT}）",
        )
        parser.add_argument(
            "--timeout",
            type=float,
            default=None,
            help=f"读响应超时秒数（默认取环境变量 {ENV_TIMEOUT} 或 {DEFAULT_TIMEOUT}）",
        )
        args, _ = parser.parse_known_args(argv)
        base = cls.from_env()
        return cls(
            host=args.host or base.host,
            port=args.port if args.port is not None else base.port,
            timeout=args.timeout if args.timeout is not None else base.timeout,
        )

    @property
    def endpoint(self) -> str:
        return f"{self.host}:{self.port}"
