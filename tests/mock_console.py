"""模拟 skynet debug console（HTTP POST 通道），用于测试。

行为对齐真实服务（service/debug_console.lua + lualib/http/httpd.lua）：
- 连接建立后先发送 `Welcome to skynet console\\n`
- 读取 HTTP 请求头至 `\\r\\n\\r\\n`，按 content-length 精确读取 body
- 把 body 当命令行：命中 responses 表 → 输出 + `<CMD OK>`；
  未知命令 → `Invalid command, type help for command list` + `<CMD Error>`
- 特殊命令：`hang`（延迟 5 秒再响应，用于超时测试）、
  `drop`（直接断开且无 `<CMD OK>` 标记，用于无标记测试）
- `flaky_first=True` 时第一次连接直接断开（用于重试测试）

可独立运行：`python -m tests.mock_console`，输出监听端口供冒烟测试使用。
"""
from __future__ import annotations

import socket
import threading
import time

DEFAULT_RESPONSES = {
    "help": "help\tThis help message\nlist\tList all the service",
    "list": ":01000004\tsnlua cmaster\n:01000005\tsnlua cslave",
    "stat": "1\t0\t0\t100",
    "mem": "1\t1024K",
    "getenv": "standalone\t0.0.0.0:2013",
}


class MockSkynetConsole:
    """线程内运行的 mock skynet debug console。"""

    def __init__(
        self,
        responses: dict[str, str] | None = None,
        welcome: bool = True,
        flaky_first: bool = False,
    ) -> None:
        self.responses = responses if responses is not None else dict(DEFAULT_RESPONSES)
        self.welcome = welcome
        self.flaky_first = flaky_first
        self._conn_count = 0
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(8)
        self.port = self._sock.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    @property
    def host(self) -> str:
        return "127.0.0.1"

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass

    def __enter__(self) -> "MockSkynetConsole":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _serve(self) -> None:
        while True:
            try:
                conn, _ = self._sock.accept()
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _read_request(self, conn: socket.socket) -> str | None:
        """读取 HTTP 请求头与 body，返回命令行；连接中断返回 None。"""
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = conn.recv(4096)
            if not chunk:
                return None
            data += chunk
        head, _, body = data.partition(b"\r\n\r\n")
        length = 0
        for line in head.split(b"\r\n")[1:]:
            if line.lower().startswith(b"content-length:"):
                try:
                    length = int(line.split(b":", 1)[1].strip())
                except ValueError:
                    length = 0
        while len(body) < length:
            chunk = conn.recv(4096)
            if not chunk:
                return None
            body += chunk
        return body[:length].decode("utf-8", errors="replace")

    def _handle(self, conn: socket.socket) -> None:
        self._conn_count += 1
        try:
            if self.flaky_first and self._conn_count == 1:
                return  # 第一次连接直接断开，无任何响应
            if self.welcome:
                conn.sendall(b"Welcome to skynet console\n")
            cmdline = self._read_request(conn)
            if cmdline is None:
                return
            first = cmdline.strip().split(None, 1)[0] if cmdline.strip() else ""
            if first == "hang":
                time.sleep(5)
                return
            if first == "drop":
                return  # 直接关闭，无 <CMD OK> 标记
            if first in self.responses:
                out = self.responses[first]
                conn.sendall(out.encode("utf-8") + b"\n<CMD OK>\n")
            else:
                conn.sendall(
                    b"Invalid command, type help for command list\n<CMD Error>\n"
                )
        finally:
            conn.close()


if __name__ == "__main__":
    mock = MockSkynetConsole()
    print(f"Mock skynet console listening on {mock.host}:{mock.port}", flush=True)
    print(f"Try: python scripts/smoke_test.py --port {mock.port}", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        mock.close()
        print("\nclosed")
