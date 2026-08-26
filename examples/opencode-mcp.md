# 接入 opencode（Windows 侧，经 wsl.exe 桥接到 WSL 内的 MCP 进程）

前提：已在 WSL 内装好依赖（见 README「安装」），skynet 已启动 debug console（默认 8000 端口）。

## 方式一：项目级 opencode.json（推荐，随仓库走）

把 `examples/opencode.json` 复制到项目根目录，或直接写 `opencode.json`：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "skynet": {
        "type": "local",
        "command": ["wsl", "-d", "Ubuntu", "--", "/home/losophy/skynet-mcp/.venv/bin/python", "/home/losophy/skynet-mcp/skynet_mcp/main.py"],
        "environment": { "SKYNET_CONSOLE_PORT": "8000" }
      }
    }
  }
}
```

## 方式二：全局配置（所有项目生效）

写入 `~/.config/opencode/opencode.json`（Windows 为 `%USERPROFILE%\.config\opencode\opencode.json`），
内容同上。

## 如果 opencode 本身就跑在 WSL 里

直接把 command 换成 WSL 内的 venv python，去掉 wsl.exe 桥接：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "skynet": {
        "type": "local",
        "command": ["/home/losophy/skynet-mcp/.venv/bin/python", "/home/losophy/skynet-mcp/skynet_mcp/main.py"],
        "environment": { "SKYNET_CONSOLE_PORT": "8000" }
      }
    }
  }
}
```

## 生效与验证

- 改完配置后**重启 opencode**，或在 TUI 里用 `/mcp` 命令查看/重新加载 MCP 连接
- 确认 WSL 内 venv 能启动 MCP 进程：

```bash
wsl -d Ubuntu -- /home/losophy/skynet-mcp/.venv/bin/python -c "from skynet_mcp.main import mcp; print('tools:', len(mcp._tool_manager._tools))"
```

- 或直接跑冒烟测试确认后端通道：

```bash
wsl -d Ubuntu -- /home/losophy/skynet-mcp/.venv/bin/python /home/losophy/skynet-mcp/scripts/smoke_test.py --port 8000
```

## 常见问题

- **Windows 上 wsl.exe 找不到发行版**：`wsl -l -v` 查看发行版名，把 `-d Ubuntu` 换成实际名称。
- **连接被拒绝**：确认 skynet 启动脚本里有 `skynet.newservice("debug_console", 8000)`，且端口一致。
- **端口不通**：debug console 只监听 127.0.0.1。若 MCP 在 Windows 侧且 WSL2 localhost 转发失效，参考 README「部署方式 2」。
