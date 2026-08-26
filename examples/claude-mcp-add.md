# 接入 Claude Code（Windows 侧，经 wsl.exe 桥接到 WSL 内的 MCP 进程）

前提：已在 WSL 内装好依赖（见 README「安装」），skynet 已启动 debug console（默认 8000 端口）。

## 方式一：Claude Code 自带命令

```bash
claude mcp add skynet -- wsl -d Ubuntu -- /home/losophy/skynet-mcp/.venv/bin/python /home/losophy/skynet-mcp/skynet_mcp/main.py
```

如需自定义端口：

```bash
claude mcp add skynet --env SKYNET_CONSOLE_PORT=8001 -- wsl -d Ubuntu -- /home/losophy/skynet-mcp/.venv/bin/python /home/losophy/skynet-mcp/skynet_mcp/main.py
```

查看/移除：

```bash
claude mcp list
claude mcp remove skynet
```

## 方式二：项目级 .mcp.json（推荐，随仓库走）

把 `examples/mcp.json` 复制到项目根目录，或直接写：

```json
{
  "mcpServers": {
    "skynet": {
      "command": "wsl",
      "args": ["-d", "Ubuntu", "--", "/home/losophy/skynet-mcp/.venv/bin/python", "/home/losophy/skynet-mcp/skynet_mcp/main.py"],
      "env": { "SKYNET_CONSOLE_PORT": "8000" }
    }
  }
}
```

## 如果 coding agent 本身就跑在 WSL 里

直接把 command 换成 WSL 内的 venv python：

```json
{
  "mcpServers": {
    "skynet": {
      "command": "/home/losophy/skynet-mcp/.venv/bin/python",
      "args": ["/home/losophy/skynet-mcp/skynet_mcp/main.py"],
      "env": { "SKYNET_CONSOLE_PORT": "8000" }
    }
  }
}
```

## 验证

```bash
# 确认 WSL 内 venv 能启动 MCP 进程
wsl -d Ubuntu -- /home/losophy/skynet-mcp/.venv/bin/python -c "from skynet_mcp.main import mcp; print('tools:', len(mcp._tool_manager._tools))"
```

或直接跑冒烟测试确认后端通道：

```bash
wsl -d Ubuntu -- /home/losophy/skynet-mcp/.venv/bin/python /home/losophy/skynet-mcp/scripts/smoke_test.py --port 8000
```

## 常见问题

- **Windows 上 wsl.exe 找不到发行版**：`wsl -l -v` 查看发行版名，把 `-d Ubuntu` 换成实际名称。
- **连接被拒绝**：确认 skynet 启动脚本里有 `skynet.newservice("debug_console", 8000)`，且端口一致。
- **端口不通**：debug console 只监听 127.0.0.1。若 MCP 在 Windows 侧且 WSL2 localhost 转发失效，参考 README「部署方式 2」。
