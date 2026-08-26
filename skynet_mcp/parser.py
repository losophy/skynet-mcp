"""解析 skynet debug console 的裸文本响应。

服务端（service/debug_console.lua）的响应特征（已从源码核实）：
- 连接建立后先输出一行 `Welcome to skynet console`
- 命令输出是纯文本，多值用 `\\t` 连接，表结果按键排序每行 `key\\tvalue`
- 成功以 `<CMD OK>` 结尾，失败以 `<CMD Error>` 结尾（且无 HTTP 状态行，
  所以 curl 访问需要 `--http0.9`）
- 输出结束后服务端关闭连接
"""
from __future__ import annotations

from dataclasses import dataclass

WELCOME_LINE = "Welcome to skynet console"
CMD_OK = "<CMD OK>"
CMD_ERROR = "<CMD Error>"


@dataclass
class SkynetResult:
    """一次命令的执行结果。"""

    ok: bool
    output: str
    raw: str

    @property
    def has_marker(self) -> bool:
        """是否收到了服务端的 <CMD OK>/<CMD Error> 结束标记。"""
        return self.raw.rstrip().endswith((CMD_OK, CMD_ERROR))


def parse_response(raw: bytes | str) -> SkynetResult:
    """把服务端裸文本响应解析为 SkynetResult。

    - 剥离首行的 Welcome 欢迎语
    - 识别并剥离末行的 <CMD OK> / <CMD Error> 标记
    - 没有结束标记（连接中断/服务端异常）视为失败
    """
    if isinstance(raw, bytes):
        text = raw.decode("utf-8", errors="replace")
    else:
        text = raw

    lines = text.splitlines()
    if lines and lines[0] == WELCOME_LINE:
        lines = lines[1:]

    if lines and lines[-1] == CMD_OK:
        return SkynetResult(ok=True, output="\n".join(lines[:-1]), raw=text)
    if lines and lines[-1] == CMD_ERROR:
        return SkynetResult(ok=False, output="\n".join(lines[:-1]), raw=text)

    # 无结束标记：连接被中断或响应被截断
    return SkynetResult(ok=False, output="\n".join(lines), raw=text)
