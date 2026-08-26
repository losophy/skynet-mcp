"""MCP 工具层：把 skynet debug console 的每个命令映射为一个工具。

工具名与 skynet 命令同名（MCP 工具按 server 命名空间隔离，不会冲突）。
每个工具的 description 里标注了：功能说明、底层命令格式、地址写法、
以及危险等级（【危险】/⚠）。

命令行的拼装规则：参数之间用空格连接，POST body 整体原样发给服务端，
引号/逗号/路径一律不转义（服务端 docmd 原样执行）。
"""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from . import backend
from .config import Config
from .parser import SkynetResult

_cfg: Config = Config()

ADDR_HELP = (
    "服务地址，支持三种写法：`:01000001`（八位十六进制）、`1`（简写，"
    "省略 harbor 前缀与连续 0）、`.名字`（本地服务名）。可先用 list 工具查看全部地址。"
)

DANGER = "【危险】此命令会影响运行中的服务，请确认后再调用。"


def configure(cfg: Config) -> None:
    """设置全局连接配置（main 启动时调用）。"""
    global _cfg
    _cfg = cfg


def _run(cmdline: str, retryable: bool = True) -> str:
    """执行命令；失败时抛出带服务端错误文本的异常。"""
    result: SkynetResult = backend.execute(_cfg, cmdline, allow_retry=retryable)
    if not result.ok:
        raise backend.SkynetConsoleError(
            f"skynet 命令执行失败（`{cmdline}`）：{result.output or result.raw}"
        )
    return result.output


# ---------------------------------------------------------------------------
# 全局/无参命令
# ---------------------------------------------------------------------------


def tool_help() -> str:
    """查看 skynet debug console 当前支持的全部命令及用法（help 命令输出）。

    底层命令：`help`。调试控制台版本可能升级，实际支持命令以本工具输出为准。
    """
    return _run("help")


def tool_clearcache() -> str:
    """清空 lua 代码缓存（clearcache 命令）。

    底层命令：`clearcache`。⚠ 会丢弃已缓存的服务代码，配合 start 重启服务生效。
    """
    return _run("clearcache", retryable=False)


def tool_list() -> str:
    """列出所有活动服务及其启动命令参数（list 命令输出）。

    底层命令：`list`。每行格式：`地址\\t启动方式 参数`，例如
    `:01000004\tsnlua cmaster`。拿到地址后可用于其他工具（kill/info/task 等）。
    """
    return _run("list")


def tool_service() -> str:
    """列出所有唯一（unique）lua 服务，以及发往不存在服务的挂起请求（service 命令）。

    底层命令：`service`。
    """
    return _run("service")


def tool_stat(ti: Annotated[int | None, Field(description="超时 tick，默认 300（约 3 秒）")] = 300) -> str:
    """列出所有 lua 服务的消息队列长度、挂起请求数、处理消息总数（stat 命令）。

    底层命令：`stat [ti]`。若 config 里 profile=true 还会报告 CPU 时间。
    注意：需要挨个向所有服务发消息并等待回应，服务过载时可能耗时较长。
    """
    cmd = "stat" if ti is None else f"stat {ti}"
    return _run(cmd)


def tool_mem(ti: Annotated[int | None, Field(description="超时 tick，默认 300（约 3 秒）")] = 300) -> str:
    """让所有 lua 服务汇报自身内存占用（mem 命令，仅 lua vm 内存）。

    底层命令：`mem [ti]`。C 模块内存请用 cmem/jmem。
    """
    cmd = "mem" if ti is None else f"mem {ti}"
    return _run(cmd)


def tool_gc(ti: Annotated[int | None, Field(description="超时 tick，默认 300（约 3 秒）")] = 300) -> str:
    """强制所有 lua 服务执行一次垃圾回收并报告回收后内存（gc 命令）。

    底层命令：`gc [ti]`。会触发一次 full GC，可能短暂影响服务性能。
    """
    cmd = "gc" if ti is None else f"gc {ti}"
    return _run(cmd)


def tool_netstat() -> str:
    """列出网络连接概况（netstat 命令）。

    底层命令：`netstat`。包含每个连接的读写字节数、发送缓冲、活跃时间等。
    """
    return _run("netstat")


def tool_cmem() -> str:
    """显示 C 层内存信息（cmem 命令，memory.info/total/block）。

    底层命令：`cmem`。对应每个服务占用的 C 模块内存。
    """
    return _run("cmem")


def tool_jmem() -> str:
    """显示 jemalloc 内存统计（jmem 命令）。

    底层命令：`jmem`。需要 skynet 以 jemalloc 编译并开启统计。
    """
    return _run("jmem")


def tool_dumpheap() -> str:
    """导出当前堆（heap）profile 数据（dumpheap 命令）。

    底层命令：`dumpheap`。需先 profactive on 开启 jemalloc heap profiling。
    """
    return _run("dumpheap", retryable=False)


def tool_profactive(flag: Annotated[Literal["on", "off"] | None, Field(description="on 开启 / off 关闭，缺省时仅查询当前状态")] = None) -> str:
    """开启/关闭/查询 jemalloc 堆分析（profactive 命令）。

    底层命令：`profactive [on|off]`。返回形如 `heap profilling is active`。
    """
    cmd = "profactive" if flag is None else f"profactive {flag}"
    return _run(cmd)


# ---------------------------------------------------------------------------
# 启动类命令
# ---------------------------------------------------------------------------


def tool_start(args: Annotated[list[str], Field(description="服务名及其启动参数，例如 [\"watchdog\", \"8001\"]")]) -> str:
    """用 skynet.newservice 启动一个新的 lua 服务（start 命令）。

    底层命令：`start <服务名> [args...]`。⚠ 会启动新服务。
    返回：`地址\\t服务名 参数`，例如 `:01000011\twatchdog 8001`。
    """
    return _run("start " + " ".join(args), retryable=False)


def tool_log(args: Annotated[list[str], Field(description="服务名及其启动参数，例如 [\"watchdog\"]")]) -> str:
    """启动一个新的 lua 服务并开启日志（log 命令，LOGLAUNCH）。

    底层命令：`log <服务名> [args...]`。⚠ 会启动新服务。
    """
    return _run("log " + " ".join(args), retryable=False)


def tool_snax(args: Annotated[list[str], Field(description="snax 服务名及其启动参数，例如 [\"simpledb\"]")]) -> str:
    """用 snax.newservice 启动一个新的 snax 服务（snax 命令）。

    底层命令：`snax <服务名> [args...]`。⚠ 会启动新服务。
    """
    return _run("snax " + " ".join(args), retryable=False)


# ---------------------------------------------------------------------------
# 单服务操作命令
# ---------------------------------------------------------------------------


def tool_kill(addr: Annotated[str, Field(description=ADDR_HELP)]) -> str:
    """强制中止一个 lua 服务（kill 命令，KILL）。

    底层命令：`kill <addr>`。与 exit 不同，kill 是强杀，不走正常退出流程。
    【危险】此命令会直接中止运行中的服务，请确认后再调用。
    """
    return _run(f"kill {addr}", retryable=False)


def tool_exit(addr: Annotated[str, Field(description=ADDR_HELP)]) -> str:
    """让一个 lua 服务正常退出（exit 命令，发送 debug EXIT）。

    底层命令：`exit <addr>`。优先于 kill 使用。
    【危险】此命令会终止运行中的服务，请确认后再调用。
    """
    return _run(f"exit {addr}", retryable=False)


def tool_info(
    addr: Annotated[str, Field(description=ADDR_HELP)],
    args: Annotated[list[str] | None, Field(description="额外参数（可选）")] = None,
) -> str:
    """让一个 lua 服务汇报内部信息（info 命令，debug INFO，见 Profile）。

    底层命令：`info <addr> [args...]`。返回消息队列、挂起请求、协程数等运行时信息。
    """
    cmd = f"info {addr}"
    if args:
        cmd += " " + " ".join(args)
    return _run(cmd)


def tool_signal(addr: Annotated[str, Field(description=ADDR_HELP)], sig: Annotated[int | None, Field(description="信号值，默认 0")] = None) -> str:
    """向服务发送一个信号（signal 命令，非系统信号）。

    底层命令：`signal <addr> [sig]`。服务陷入死循环时，默认信号会打断正在执行的
    lua 字节码并抛出带调用栈的 error，是排查 endless loop 的最佳方法。
    【危险】信号会打断服务当前执行的代码，请确认后再调用。
    """
    cmd = f"signal {addr}" if sig is None else f"signal {addr} {sig}"
    return _run(cmd, retryable=False)


def tool_task(addr: Annotated[str, Field(description=ADDR_HELP)]) -> str:
    """显示一个服务中所有被挂起请求的调用栈（task 命令，debug TASK）。

    底层命令：`task <addr>`。用于定位服务卡在哪个请求上。
    """
    return _run(f"task {addr}")


def tool_uniqtask(addr: Annotated[str, Field(description=ADDR_HELP)]) -> str:
    """显示一个服务中唯一（unique）任务被挂起请求的调用栈（uniqtask 命令）。

    底层命令：`uniqtask <addr>`。
    """
    return _run(f"uniqtask {addr}")


def tool_killtask(addr: Annotated[str, Field(description=ADDR_HELP)], threadname: Annotated[str, Field(description="线程名，见 task 命令输出的 threadname 列")]) -> str:
    """终止指定线程（killtask 命令，debug KILLTASK）。

    底层命令：`killtask <addr> <threadname>`。⚠ 会中断目标线程，谨慎使用。
    """
    return _run(f"killtask {addr} {threadname}", retryable=False)


def tool_inject(
    addr: Annotated[str, Field(description=ADDR_HELP)],
    filepath: Annotated[str, Field(description="要注入的 lua 脚本路径，注意是 skynet 服务器视角的路径（与 MCP 进程可能不同机/不同文件系统）")],
    args: Annotated[list[str] | None, Field(description="传给脚本的额外参数")] = None,
) -> str:
    """把脚本注入到指定服务中运行（inject 命令，常用于热更新补丁）。

    底层命令：`inject <addr> <file.lua> [args...]`。
    【危险】脚本会在目标服务的 lua 环境里执行，可改动服务内部状态，请确认后再调用。
    路径必须能从 skynet 进程访问（如 WSL 内的绝对路径）。
    """
    cmd = f"inject {addr} {filepath}"
    if args:
        cmd += " " + " ".join(args)
    return _run(cmd, retryable=False)


def tool_dbgcmd(
    addr: Annotated[str, Field(description=ADDR_HELP)],
    cmd: Annotated[str, Field(description="底层 debug 协议命令名，如 TASK/INFO/PING/RUN/TERM/TRACELOG")],
    args: Annotated[list[str] | None, Field(description="debug 命令参数")] = None,
) -> str:
    """向服务透传任意底层 debug 命令（dbgcmd 命令）。

    底层命令：`dbgcmd <addr> <cmd> [args...]`。⚠ 可执行任意 debug 协议操作，谨慎使用。
    """
    line = f"dbgcmd {addr} {cmd}"
    if args:
        line += " " + " ".join(args)
    return _run(line, retryable=False)


def tool_ping(addr: Annotated[str, Field(description=ADDR_HELP)]) -> str:
    """测量到服务的往返耗时（ping 命令，debug PING）。

    底层命令：`ping <addr>`。返回耗时（tick 数），可用于判断服务是否卡死。
    """
    return _run(f"ping {addr}")


def tool_trace(
    addr: Annotated[str, Field(description=ADDR_HELP)],
    proto: Annotated[str | None, Field(description="协议名，仅跟踪该协议")] = None,
    flag: Annotated[Literal["on", "off"] | None, Field(description="on 开启协议跟踪 / off 关闭")] = None,
) -> str:
    """开启/关闭服务的协议跟踪（trace 命令，debug TRACELOG）。

    底层命令：`trace <addr> [proto] [on|off]`。不传 proto 时跟踪全部协议。
    """
    cmd = f"trace {addr}"
    if proto is not None:
        cmd += f" {proto}"
    if flag is not None:
        cmd += f" {flag}"
    return _run(cmd)


def tool_logon(addr: Annotated[str, Field(description=ADDR_HELP)]) -> str:
    """开始把服务的所有输入消息记录到文件（logon 命令）。

    底层命令：`logon <addr>`。需要 config 里配置 logpath。⚠ 会持续写日志文件。
    """
    return _run(f"logon {addr}", retryable=False)


def tool_logoff(addr: Annotated[str, Field(description=ADDR_HELP)]) -> str:
    """停止记录服务的输入消息（logoff 命令）。

    底层命令：`logoff <addr>`。
    """
    return _run(f"logoff {addr}", retryable=False)


def tool_call(
    addr: Annotated[str, Field(description=ADDR_HELP)],
    expr: Annotated[str, Field(description=(
        "要调用的 lua 接口名和参数表达式，如 `\"foo\", 1, \"bar\"`。"
        "接口名和字符串参数必须带引号、以逗号分隔；表达式会被服务端 `load(\"return \"..expr)` 求值。"
        "请原样传参，不要自行转义或加括号。"
    ))],
) -> str:
    """调用一个服务的 lua 类型接口（call 命令）。

    底层命令：`call <addr> <lua表达式>`，例如 `call 3 "foo", 1, "bar"`。
    address 支持服务名方式（如 `.watchdog`）。
    【危险】表达式在 skynet 进程内执行，可调用任意 lua 接口，请确认后再调用。
    返回值为接口的返回值（可能有多个）。
    """
    return _run(f"call {addr} {expr}", retryable=False)


def tool_getenv(name: Annotated[str, Field(description="环境变量名，如 standalone / logpath")]) -> str:
    """读取 skynet 环境变量（getenv 命令，skynet.getenv）。

    底层命令：`getenv <name>`。返回 `名字\\t值`。
    """
    return _run(f"getenv {name}")


def tool_setenv(name: Annotated[str, Field(description="环境变量名")], value: Annotated[str, Field(description="新值")]) -> str:
    """设置 skynet 环境变量（setenv 命令，skynet.setenv）。

    底层命令：`setenv <name> <value>`。⚠ 影响全局配置，谨慎使用。
    """
    return _run(f"setenv {name} {value}", retryable=False)


# ---------------------------------------------------------------------------
# 兜底工具
# ---------------------------------------------------------------------------


def tool_raw_command(command_line: Annotated[str, Field(description=(
    "要原样发送给 skynet debug console 的完整命令行，例如 `list` 或 "
    "`call 3 \"foo\", 1` 或 `inject 3 /home/losophy/patch.lua`。"
    "完全跳过 schema 校验，命令名拼写错误会得到 `<CMD Error>`。"
))]) -> str:
    """原样执行任意 skynet debug console 命令（兜底工具）。

    底层命令：直接透传命令行。
    【危险】可执行任意命令，请确认后再调用。
    适用于本服务器未单独封装的新命令/未来版本命令；`debug` 交互式命令除外
    （需要持久会话，HTTP 通道不支持，请用 telnet/nc 手动连接）。
    """
    cmd = backend.first_word(command_line)
    retryable = cmd in backend.READONLY_COMMANDS
    return _run(command_line, retryable=retryable)


# ---------------------------------------------------------------------------
# 注册
# ---------------------------------------------------------------------------

TOOL_FUNCTIONS: list[tuple[str, object]] = [
    ("help", tool_help),
    ("clearcache", tool_clearcache),
    ("list", tool_list),
    ("service", tool_service),
    ("stat", tool_stat),
    ("mem", tool_mem),
    ("gc", tool_gc),
    ("netstat", tool_netstat),
    ("cmem", tool_cmem),
    ("jmem", tool_jmem),
    ("dumpheap", tool_dumpheap),
    ("profactive", tool_profactive),
    ("start", tool_start),
    ("log", tool_log),
    ("snax", tool_snax),
    ("kill", tool_kill),
    ("exit", tool_exit),
    ("info", tool_info),
    ("signal", tool_signal),
    ("task", tool_task),
    ("uniqtask", tool_uniqtask),
    ("killtask", tool_killtask),
    ("inject", tool_inject),
    ("dbgcmd", tool_dbgcmd),
    ("ping", tool_ping),
    ("trace", tool_trace),
    ("logon", tool_logon),
    ("logoff", tool_logoff),
    ("call", tool_call),
    ("getenv", tool_getenv),
    ("setenv", tool_setenv),
    ("raw_command", tool_raw_command),
]


def register_all(mcp) -> None:
    """把全部工具注册到 FastMCP 实例上。"""
    for name, fn in TOOL_FUNCTIONS:
        mcp.tool(name=name)(fn)
