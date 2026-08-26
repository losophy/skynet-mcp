"""MCP 服务器入口。

启动方式（stdio 传输，由 MCP 客户端进程拉起）：
    skynet-mcp 或 python -m skynet_mcp.main [--host H] [--port P] [--timeout T]

连接参数也可用环境变量覆盖：SKYNET_CONSOLE_HOST / SKYNET_CONSOLE_PORT /
SKYNET_CONSOLE_TIMEOUT（详见 config.py）。
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from . import tools
from .config import Config

mcp = FastMCP("skynet-debug-console")

# 注册全部 32 个工具
tools.register_all(mcp)


@mcp.resource("skynet://services")
def services() -> str:
    """实时获取 skynet 全部服务列表（list 命令输出），含地址与启动参数。"""
    return tools.tool_list()


@mcp.resource("skynet://help")
def help_text() -> str:
    """skynet debug console 当前支持的全部命令及用法（help 命令输出）。"""
    return tools.tool_help()


@mcp.prompt()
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


def main(argv: list[str] | None = None) -> None:
    """MCP 服务器主入口。"""
    cfg = Config.from_args(argv)
    tools.configure(cfg)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
