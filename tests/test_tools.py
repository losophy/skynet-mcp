"""tools 单元测试：参数 → 命令行拼装、危险命令不重试、错误抛出。"""
import pytest

from skynet_mcp import tools
from skynet_mcp.backend import SkynetConsoleError
from skynet_mcp.config import Config
from skynet_mcp.parser import SkynetResult


@pytest.fixture(autouse=True)
def _configure():
    tools.configure(Config(host="127.0.0.1", port=9999, timeout=1))
    yield


@pytest.fixture
def capture(monkeypatch):
    """拦截 backend.execute，记录 (cmdline, allow_retry) 并返回固定成功结果。"""
    calls: list[tuple[str, bool]] = []

    def fake_execute(cfg, cmdline, allow_retry=True):
        calls.append((cmdline, allow_retry))
        return SkynetResult(ok=True, output="ok-output", raw="ok-output\n<CMD OK>\n")

    monkeypatch.setattr(tools.backend, "execute", fake_execute)
    return calls


# ---------------------------------------------------------------------------
# 参数 → 命令行拼装
# ---------------------------------------------------------------------------


def test_list(capture):
    assert tools.tool_list() == "ok-output"
    assert capture == [("list", True)]


def test_help(capture):
    tools.tool_help()
    assert capture[-1] == ("help", True)


def test_kill(capture):
    tools.tool_kill("3")
    assert capture == [("kill 3", False)]  # 危险命令不重试


def test_exit(capture):
    tools.tool_exit(":01000004")
    assert capture[-1] == ("exit :01000004", False)


def test_call_keeps_quotes_and_commas(capture):
    tools.tool_call("3", '"foo", 1, "bar"')
    assert capture[-1][0] == 'call 3 "foo", 1, "bar"'
    assert capture[-1][1] is False


def test_call_service_name_address(capture):
    tools.tool_call(".watchdog", '"restart"')
    assert capture[-1][0] == 'call .watchdog "restart"'


def test_call_short_address(capture):
    tools.tool_call("1", '"get"')
    assert capture[-1][0] == 'call 1 "get"'


def test_inject_with_args(capture):
    tools.tool_inject("3", "/home/losophy/patch.lua", ["1", "2"])
    assert capture[-1][0] == "inject 3 /home/losophy/patch.lua 1 2"


def test_inject_without_args(capture):
    tools.tool_inject("3", "/home/losophy/patch.lua")
    assert capture[-1][0] == "inject 3 /home/losophy/patch.lua"


def test_stat_default_and_explicit(capture):
    tools.tool_stat()
    assert capture[-1][0] == "stat 300"  # 默认 ti=300
    tools.tool_stat(None)
    assert capture[-1][0] == "stat"
    tools.tool_stat(100)
    assert capture[-1][0] == "stat 100"


def test_mem_gc(capture):
    tools.tool_mem(50)
    assert capture[-1][0] == "mem 50"
    tools.tool_gc()
    assert capture[-1][0] == "gc 300"


def test_signal(capture):
    tools.tool_signal("3")
    assert capture[-1][0] == "signal 3"
    tools.tool_signal("3", 0)
    assert capture[-1][0] == "signal 3 0"
    assert capture[-1][1] is False


def test_trace(capture):
    tools.tool_trace("3")
    assert capture[-1][0] == "trace 3"
    tools.tool_trace("3", "lua", "on")
    assert capture[-1][0] == "trace 3 lua on"
    tools.tool_trace("3", None, "off")
    assert capture[-1][0] == "trace 3 off"


def test_start_log_snax(capture):
    tools.tool_start(["watchdog", "8001"])
    assert capture[-1][0] == "start watchdog 8001"
    assert capture[-1][1] is False
    tools.tool_log(["watchdog"])
    assert capture[-1][0] == "log watchdog"
    tools.tool_snax(["simpledb"])
    assert capture[-1][0] == "snax simpledb"


def test_info_with_args(capture):
    tools.tool_info("3")
    assert capture[-1][0] == "info 3"
    tools.tool_info("3", ["lua"])
    assert capture[-1][0] == "info 3 lua"


def test_dbgcmd(capture):
    tools.tool_dbgcmd("3", "TASK")
    assert capture[-1][0] == "dbgcmd 3 TASK"
    tools.tool_dbgcmd("3", "INFO", ["lua"])
    assert capture[-1][0] == "dbgcmd 3 INFO lua"


def test_setenv_getenv(capture):
    tools.tool_setenv("standalone", "0.0.0.0:2013")
    assert capture[-1][0] == "setenv standalone 0.0.0.0:2013"
    assert capture[-1][1] is False
    tools.tool_getenv("standalone")
    assert capture[-1][0] == "getenv standalone"
    assert capture[-1][1] is True


def test_raw_command_passthrough_side_effect(capture):
    tools.tool_raw_command("setenv standalone 0.0.0.0:2013")
    assert capture[-1][0] == "setenv standalone 0.0.0.0:2013"
    assert capture[-1][1] is False  # 副作用命令不重试


def test_raw_command_readonly_retry(capture):
    tools.tool_raw_command("list")
    assert capture[-1][1] is True


def test_raw_command_unknown_keeps_verbatim(capture):
    tools.tool_raw_command("  some future-cmd arg1")
    assert capture[-1][0] == "  some future-cmd arg1"


# ---------------------------------------------------------------------------
# 错误处理
# ---------------------------------------------------------------------------


def test_error_raises_with_server_text(monkeypatch):
    def fake_execute(cfg, cmdline, allow_retry=True):
        return SkynetResult(ok=False, output="boom", raw="boom\n<CMD Error>\n")

    monkeypatch.setattr(tools.backend, "execute", fake_execute)
    with pytest.raises(SkynetConsoleError, match="boom"):
        tools.tool_list()


def test_raw_command_debug_rejected():
    # reject 发生在建立连接之前：使用真实 execute（不 mock），端口随便给
    tools.configure(Config(host="127.0.0.1", port=1, timeout=1))
    with pytest.raises(SkynetConsoleError, match="telnet"):
        tools.tool_raw_command("debug 3")


# ---------------------------------------------------------------------------
# 注册完整性
# ---------------------------------------------------------------------------


def test_all_tools_have_docstrings_and_valid_names():
    for name, fn in tools.TOOL_FUNCTIONS:
        assert fn.__doc__, f"工具 {name} 缺少 docstring（FastMCP 用它做工具描述）"
        assert name.isidentifier(), f"工具名 {name} 不是合法标识符"


def test_register_all():
    class FakeMCP:
        def __init__(self):
            self.registered = {}

        def tool(self, name=None, **kw):
            def deco(fn):
                self.registered[name or fn.__name__] = fn
                return fn

            return deco

    fake = FakeMCP()
    tools.register_all(fake)
    assert len(fake.registered) == 32
    expected = {name for name, _ in tools.TOOL_FUNCTIONS}
    assert set(fake.registered) == expected
