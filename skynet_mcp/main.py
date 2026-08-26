"""MCP 服务器入口（streamable-http 传输，独立启动）。

启动方式：
    python -m skynet_mcp.main [--http-host H] [--http-port P] [--host H] [--port P] [--timeout T]

- `--http-host` / `--http-port`：HTTP 监听地址/端口（默认 127.0.0.1:8765）
- `--host` / `--port` / `--timeout`：skynet debug console 连接参数
  （也可用环境变量覆盖：SKYNET_CONSOLE_HOST / SKYNET_CONSOLE_PORT /
  SKYNET_CONSOLE_TIMEOUT，详见 config.py）

MCP 端点：`http://<http-host>:<http-port>/mcp`（如 `http://127.0.0.1:8765/mcp`）。
opencode / skynet-mcp-client 等客户端通过该端点以 streamable-http 协议连接。
"""
from __future__ import annotations

import argparse

from mcp.server.fastmcp import FastMCP

from . import tools
from .config import Config

DEFAULT_HTTP_HOST = "127.0.0.1"
DEFAULT_HTTP_PORT = 8765


def services() -> str:
    """实时获取 skynet 全部服务列表（list 命令输出），含地址与启动参数。"""
    return tools.tool_list()


def help_text() -> str:
    """skynet debug console 当前支持的全部命令及用法（help 命令输出）。"""
    return tools.tool_help()


def skynet_troubleshoot(symptom: str) -> str:
    """根据症状生成 skynet 问题排查步骤模板。"""
    return (
        f"用户在排查 skynet 问题，症状：{symptom}\n\n"
        "请按以下顺序排查（从只读开始，谨慎使用危险命令）：\n"
        "1. 用 list 查看所有服务及其地址，确认相关服务是否在运行；\n"
        "2. 用 stat 查看各服务消息队列长度与挂起请求，定位过载/卡住的服务；\n"
        "3. 用 mem 查看内存占用，关注异常增长；\n"
        "4. 定位到具体服务后，用 info/task 查看其内部信息与挂起请求调用栈；\n"
        "5. 若服务疑似死循环，用 signal 打断并拿到调用栈（不要直接 kill）；\n"
        "6. 确需重启服务时，优先 exit，其次 kill；\n"
        "7. 涉及热更新时用 inject 注入补丁脚本（脚本路径是 skynet 服务器视角）。\n"
        "注意：kill/exit/inject/call/signal 会影响运行中的服务，操作前先向用户确认。"
    )


def build_mcp(
    http_host: str = DEFAULT_HTTP_HOST,
    http_port: int = DEFAULT_HTTP_PORT,
) -> FastMCP:
    """构造 FastMCP 实例（工具 + 资源 + 提示词）。

    host/port 用于 streamable-http 传输时的 uvicorn 绑定。
    用工厂而非模块级实例，避免 host/port 在 import 时被固化。
    """
    server = FastMCP("skynet-debug-console", host=http_host, port=http_port)
    tools.register_all(server)
    server.resource("skynet://services")(services)
    server.resource("skynet://help")(help_text)
    server.prompt()(skynet_troubleshoot)
    return server


def parse_http_args(
    argv: list[str] | None = None,
) -> tuple[argparse.Namespace, list[str]]:
    """解析 HTTP 监听参数，返回 (args, 剩余参数)。

    与 skynet console 连接参数（--host/--port/--timeout，见 config.py）分开解析，
    避免 --port 歧义：本函数的 --http-port 才是 HTTP 监听端口。
    """
    parser = argparse.ArgumentParser(
        prog="skynet-mcp",
        description="skynet DebugConsole MCP 服务器（streamable-http）",
    )
    parser.add_argument(
        "--http-host",
        default=DEFAULT_HTTP_HOST,
        help=f"HTTP 监听地址（默认 {DEFAULT_HTTP_HOST}）",
    )
    parser.add_argument(
        "--http-port",
        type=int,
        default=DEFAULT_HTTP_PORT,
        help=f"HTTP 监听端口（默认 {DEFAULT_HTTP_PORT}，与 skynet console 端口区分）",
    )
    args, rest = parser.parse_known_args(argv)
    return args, rest


def main(argv: list[str] | None = None) -> None:
    """MCP 服务器主入口（streamable-http，独立启动）。"""
    args, rest = parse_http_args(argv)
    cfg = Config.from_args(rest)
    tools.configure(cfg)
    server = build_mcp(args.http_host, args.http_port)
    server.run(transport="streamable-http")


if __name__ == "__main__":
    main()
