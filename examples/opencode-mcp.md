# 接入 opencode（Linux 内直连）

前提：已在 Linux 上装好依赖（见 README「安装」），skynet 已启动 debug console（默认 8000 端口）。
opencode 与 MCP 跑在同一台 Linux 上，直连 `127.0.0.1:8000`，无需任何转发。

## 方式一：项目级 opencode.json（推荐，随仓库走）

把 `examples/opencode.json` 复制到项目根目录，或直接写 `opencode.json`：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "skynet": {
      "type": "local",
      "command": ["/home/losophy/skynet-mcp/.venv/bin/python", "/home/losophy/skynet-mcp/skynet_mcp/main.py"],
      "enabled": true,
      "environment": { "SKYNET_CONSOLE_PORT": "8000" }
    }
  }
}
```

> 注意：`mcp` 下直接放服务器名（`skynet`），**没有 `servers` 嵌套层**；
> `enabled` 必填。若你的 opencode 升级后报配置无效，请以 `opencode --version`
> 对应的 schema 为准（新版为 `mcp.servers.<名字>` 结构）。

如需自定义端口，改 `environment` 里的 `SKYNET_CONSOLE_PORT` 即可。

## 方式二：全局配置（所有项目生效）

写入 `~/.config/opencode/opencode.json`，内容同上。

## 生效与验证

- 改完配置后**重启 opencode**，或在 TUI 里用 `/mcp` 命令查看/重新加载 MCP 连接
- 确认 venv 能启动 MCP 进程：

```bash
/home/losophy/skynet-mcp/.venv/bin/python -c "from skynet_mcp.main import mcp; print('tools:', len(mcp._tool_manager._tools))"
```

- 或直接跑冒烟测试确认后端通道：

```bash
/home/losophy/skynet-mcp/.venv/bin/python /home/losophy/skynet-mcp/scripts/smoke_test.py --port 8000
```

## 常见问题

- **连接被拒绝**：确认 skynet 启动脚本里有 `skynet.newservice("debug_console", 8000)`，且端口一致。
- **端口不通**：debug console 只监听 127.0.0.1。若 opencode 与 skynet 不在同一台机器，
  参考 README「部署方式 2」走 SSH 隧道。
- **路径不一致**：配置里的 `command` 路径是 MCP 所在机器的视角，换机器部署时要同步改。
