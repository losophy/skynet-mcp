"""backend 单元测试：与 mock skynet console 的通信、错误处理、重试策略。"""
import socket

import pytest

from skynet_mcp.backend import (
    SkynetConsoleError,
    build_post_request,
    execute,
    first_word,
    reject_debug,
)
from skynet_mcp.config import Config
from tests.mock_console import MockSkynetConsole


def _cfg(port: int, timeout: float = 5.0) -> Config:
    return Config(host="127.0.0.1", port=port, timeout=timeout)


def test_first_word():
    assert first_word("  list") == "list"
    assert first_word("call 3 \"foo\"") == "call"
    assert first_word("") == ""


def test_build_post_request():
    req = build_post_request('call 3 "foo", 1')
    assert req.startswith(b"POST / HTTP/1.0\r\n")
    assert b"Content-Length: 15\r\n\r\n" in req
    assert req.endswith(b'call 3 "foo", 1')


def test_build_post_request_utf8_length():
    cmd = "setenv name 中文"
    req = build_post_request(cmd)
    # Content-Length 应按 UTF-8 字节数
    assert f"Content-Length: {len(cmd.encode('utf-8'))}\r\n".encode() in req


def test_round_trip():
    with MockSkynetConsole(responses={"list": ":01000004\tsnlua cmaster"}) as mock:
        r = execute(_cfg(mock.port), "list")
    assert r.ok
    assert ":01000004\tsnlua cmaster" in r.output


def test_welcome_not_in_output():
    with MockSkynetConsole(responses={"mem": "1\t1024K"}) as mock:
        r = execute(_cfg(mock.port), "mem")
    assert r.ok
    assert "Welcome" not in r.output


def test_unknown_command_error():
    with MockSkynetConsole() as mock:
        r = execute(_cfg(mock.port), "nosuchcmd")
    assert not r.ok
    assert "Invalid command" in r.output


def test_connection_refused():
    # 先绑定端口再关闭，确保端口处于"关闭"状态
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    with pytest.raises(SkynetConsoleError, match="无法连接"):
        execute(_cfg(port), "list")


def test_debug_rejected_without_server():
    # reject 发生在建立连接之前，因此端口随便给
    with pytest.raises(SkynetConsoleError, match="telnet"):
        execute(_cfg(1), "debug 3")


def test_debug_rejected_with_leading_space():
    with pytest.raises(SkynetConsoleError):
        execute(_cfg(1), "  debug 3")


def test_reject_debug_helper():
    reject_debug("list")
    with pytest.raises(SkynetConsoleError):
        reject_debug("debug 3")


def test_timeout():
    with MockSkynetConsole() as mock:
        cfg = Config(host="127.0.0.1", port=mock.port, timeout=0.5)
        with pytest.raises(SkynetConsoleError, match="超时"):
            execute(cfg, "hang")


def test_retry_readonly_on_flaky_connection():
    with MockSkynetConsole(
        responses={"list": ":01000004\tsnlua cmaster"}, flaky_first=True
    ) as mock:
        r = execute(_cfg(mock.port), "list")
    assert r.ok
    assert ":01000004" in r.output
    assert mock._conn_count == 2  # 重试了一次


def test_no_retry_side_effect_command():
    with MockSkynetConsole(flaky_first=True) as mock:
        r = execute(_cfg(mock.port), "kill 3")
    assert not r.ok
    assert mock._conn_count == 1  # kill 有副作用，绝不重试


def test_no_retry_on_cmd_error():
    # 服务端明确返回 <CMD Error>：即使只读命令也不重试
    with MockSkynetConsole(responses={}) as mock:
        r = execute(_cfg(mock.port), "list")
    assert not r.ok
    assert "Invalid command" in r.output
    assert mock._conn_count == 1


def test_drop_connection_no_marker():
    # drop 命令直接断开且无结束标记 → 视为失败（只读命令会重试一次）
    with MockSkynetConsole(flaky_first=False) as mock:
        r = execute(_cfg(mock.port), "drop")
    assert not r.ok
    assert not r.has_marker
