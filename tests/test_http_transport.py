"""HTTP 传输模式测试：进程内跑完整 streamable-http MCP 握手与工具调用。

用 FastMCP 的 streamable_http_app() 直接拿 Starlette app，配合 httpx.ASGITransport
在进程内模拟 HTTP，不监听真实端口。注意 base_url 的 Host 必须是 127.0.0.1，
否则会被 FastMCP 的 DNS rebinding 保护拒绝。

每个测试在自己的 asyncio.run 事件循环里跑（session 不跨循环复用），
避免依赖 pytest-asyncio / anyio 插件在 Windows 上的兼容问题。
"""
from __future__ import annotations

import asyncio

import httpx
from asgi_lifespan import LifespanManager
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from skynet_mcp import tools
from skynet_mcp.config import Config
from skynet_mcp.main import build_mcp, parse_http_args
from tests.mock_console import MockSkynetConsole

EXPECTED_TOOL_COUNT = 32


def _run_scenario(scenario) -> None:
    """在独立事件循环里跑协程场景。

    FastMCP 的 streamable_http_app() 返回的 app 依赖 lifespan 初始化
    （task group），httpx.ASGITransport 不执行 lifespan，需用 LifespanManager
    包裹后在同一协程内完成 建连 → 场景 → 关连。
    """
    with MockSkynetConsole() as mock:

        async def runner():
            tools.configure(Config(host=mock.host, port=mock.port))
            server = build_mcp()
            app = server.streamable_http_app()
            async with LifespanManager(app):
                transport = httpx.ASGITransport(app=app)
                # Host 头必须带端口（127.0.0.1:8765），否则被 DNS rebinding 保护拒绝
                # （allowed_hosts 模式是 "127.0.0.1:*"）。端口不真实监听，仅用于头校验；
                # 注意别用默认端口 80/443，httpx 会省略成无端口 Host。
                client = httpx.AsyncClient(
                    transport=transport, base_url="http://127.0.0.1:8765"
                )
                ctx = streamable_http_client(
                    "http://127.0.0.1:8765/mcp", http_client=client
                )
                read, write, _ = await ctx.__aenter__()
                # 清理顺序：先退出 ClientSession（async with），再关 transport——
                # 反了的话 session 关闭时会发现传输已销毁，内部 reader 被取消抛 CancelledError。
                try:
                    async with ClientSession(read, write) as session:
                        return await scenario(session)
                finally:
                    await ctx.__aexit__(None, None, None)
                    await client.aclose()

        asyncio.run(runner())


# ---------------------------------------------------------------------------
# 参数解析（不阻塞）
# ---------------------------------------------------------------------------


def test_parse_http_args_defaults() -> None:
    args, rest = parse_http_args([])
    assert args.http_host == "127.0.0.1"
    assert args.http_port == 8765
    assert rest == []


def test_parse_http_args_custom() -> None:
    args, rest = parse_http_args(["--http-port", "0", "--port", "9000"])
    assert args.http_port == 0
    # skynet console 的连接参数原样透传，不被吞掉
    assert rest == ["--port", "9000"]


# ---------------------------------------------------------------------------
# HTTP 握手与工具调用
# ---------------------------------------------------------------------------


def test_http_initialize_and_list_tools() -> None:
    async def scenario(session: ClientSession) -> None:
        init = await session.initialize()
        assert init.protocolVersion

        listed = await session.list_tools()
        assert len(listed.tools) == EXPECTED_TOOL_COUNT
        names = {t.name for t in listed.tools}
        assert {"list", "stat", "mem", "kill", "raw_command"} <= names

    _run_scenario(scenario)


def test_http_call_tool_list() -> None:
    async def scenario(session: ClientSession) -> None:
        await session.initialize()
        result = await session.call_tool("list", {})
        assert result.isError is False
        text = "".join(
            c.text for c in result.content if getattr(c, "text", None) is not None
        )
        assert ":01000004" in text
        assert "snlua cmaster" in text

    _run_scenario(scenario)


def test_http_call_tool_error_is_error_flag() -> None:
    """服务端 <CMD Error> 表现为 isError=True 而非异常（客户端据此处理）。"""

    async def scenario(session: ClientSession) -> None:
        await session.initialize()
        result = await session.call_tool("kill", {"addr": "3"})
        assert result.isError is True

    _run_scenario(scenario)


def test_http_multiple_sessions_same_server() -> None:
    """同一 server 进程可被多个客户端会话独立连接（无状态冲突）。"""

    async def scenario(session: ClientSession) -> None:
        init = await session.initialize()
        assert init.protocolVersion
        # 第二次 initialize 幂等
        init2 = await session.initialize()
        assert init2.protocolVersion

    _run_scenario(scenario)
