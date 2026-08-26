"""与 skynet debug console 的通信层（裸 socket HTTP POST）。

为什么不用 http.client / requests：
skynet 的 debug console 响应是无 HTTP 状态行的裸文本（curl 需要
`--http0.9`），标准 HTTP 客户端无法解析，因此直接用标准库 socket
手工构造请求。

请求格式（已对照 skynet 源码 lualib/http/httpd.lua + internal.lua 核实）：
```
POST / HTTP/1.0\r\nContent-Length:<len>\r\n\r\n<命令行>
```
- 请求行须匹配 `^(%a+)%s+(.-)%s+HTTP/([%d%.]+)$`，HTTP 版本须在 1.0~1.1
- 头部行尾必须是 `\\r\\n`，空行 `\\r\\n` 结束头部
- POST 的 body 会被 debug_console.lua 的 `docmd(body)` 原样当命令行执行，
  因此 `call`/`inject` 里的引号、逗号、路径都无需转义

响应：命令输出 + `<CMD OK>`/`<CMD Error>` 标记，随后服务端主动关闭连接，
所以读到 EOF 即命令执行完毕。

安全约束：
- `debug` 命令需要持久交互式 fd 会话，HTTP 通道不支持，显式拒绝
- 有副作用的命令（kill/exit/inject/call/signal/...）绝不自动重试
"""
from __future__ import annotations

import socket

from .config import Config
from .parser import CMD_ERROR, CMD_OK, SkynetResult, parse_response

# 只读命令：连接瞬断时可安全自动重试一次
READONLY_COMMANDS = frozenset(
    {
        "help", "list", "service", "stat", "mem", "gc", "netstat", "cmem",
        "jmem", "dumpheap", "profactive", "task", "uniqtask", "info", "ping",
        "getenv", "trace", "clearcache",
    }
)

# 有副作用/危险的命令：绝不自动重试
SIDE_EFFECT_COMMANDS = frozenset(
    {
        "start", "log", "snax", "kill", "exit", "signal", "killtask",
        "inject", "dbgcmd", "logon", "logoff", "call", "setenv",
    }
)

DEBUG_COMMAND_HINT = (
    "`debug` 命令需要持久交互式终端会话（在同一连接上持续收发命令），"
    "HTTP 通道不支持。请改用 telnet/nc 手动连接：`telnet 127.0.0.1 <port>`，"
    "或改用 signal / task / info 等命令排查。"
)

_RECV_CHUNK = 65536


class SkynetConsoleError(Exception):
    """skynet debug console 通信错误（连接失败/超时/命令执行失败）。"""


def first_word(cmdline: str) -> str:
    """取命令行首词（命令名，小写）。"""
    stripped = cmdline.lstrip()
    if not stripped:
        return ""
    return stripped.split(None, 1)[0].lower()


def reject_debug(cmdline: str) -> None:
    """`debug` 命令需要交互式会话，HTTP 通道不支持，直接拒绝。"""
    if first_word(cmdline) == "debug":
        raise SkynetConsoleError(DEBUG_COMMAND_HINT)


def build_post_request(cmdline: str) -> bytes:
    """构造 POST / HTTP/1.0 请求，body 为命令行的 UTF-8 字节。"""
    body = cmdline.encode("utf-8")
    header = (
        b"POST / HTTP/1.0\r\n"
        b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n"
        b"\r\n"
    )
    return header + body


def _recv_all(sock: socket.socket) -> bytes:
    """循环 recv 直到 EOF（服务端执行完即关闭连接）。"""
    chunks: list[bytes] = []
    while True:
        try:
            data = sock.recv(_RECV_CHUNK)
        except socket.timeout as exc:
            raise SkynetConsoleError(
                "读取响应超时：命令可能仍在执行（如 stat/mem 需向每个服务广播），"
                "请稍后重试，或调大 SKYNET_CONSOLE_TIMEOUT"
            ) from exc
        except ConnectionError:
            # 服务端在读取中途关闭连接（如被 RST/中止）：Windows 上 recv
            # 可能抛 ConnectionAbortedError/ConnectionResetError 而非返回空，
            # 语义等同于 EOF
            break
        if not data:
            break
        chunks.append(data)
    return b"".join(chunks)


def _send_once(cfg: Config, cmdline: str) -> bytes:
    """建立连接、发送请求、读完整响应（单次尝试）。"""
    try:
        with socket.create_connection((cfg.host, cfg.port), timeout=cfg.timeout) as sock:
            sock.settimeout(cfg.timeout)
            sock.sendall(build_post_request(cmdline))
            return _recv_all(sock)
    except ConnectionRefusedError as exc:
        raise SkynetConsoleError(
            f"无法连接 skynet debug console（{cfg.endpoint}）：连接被拒绝。"
            "请确认已在 skynet 启动脚本里执行过 "
            'skynet.newservice("debug_console", <port>)'
        ) from exc
    except socket.gaierror as exc:
        raise SkynetConsoleError(f"无法解析主机 {cfg.host}") from exc
    except OSError as exc:
        raise SkynetConsoleError(f"连接/发送失败（{cfg.endpoint}）：{exc}") from exc


def execute(cfg: Config, cmdline: str, allow_retry: bool = True) -> SkynetResult:
    """执行一条 skynet 调试命令，返回解析后的结果。

    重试策略：仅当命令为只读命令，且失败原因是传输层问题（没有收到
    <CMD OK>/<CMD Error> 标记）时，才自动重试一次；服务端明确返回
    <CMD Error> 或命令有副作用时绝不重试。
    """
    reject_debug(cmdline)
    cmd = first_word(cmdline)
    retryable = allow_retry and cmd in READONLY_COMMANDS

    result: SkynetResult | None = None
    for _ in range(2 if retryable else 1):
        raw = _send_once(cfg, cmdline)
        result = parse_response(raw)
        if result.ok:
            return result
        if result.has_marker:
            # 服务端明确返回 <CMD Error>：重试无意义
            break

    assert result is not None
    return result
