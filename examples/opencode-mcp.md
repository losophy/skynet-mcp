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

## 在 opencode 里测试 MCP

### 1. 确认连接状态

改完配置后**重启 opencode**（或在对话里输入 `/mcp` 重新加载），然后二选一确认：

- **TUI 内**：在对话输入框输入 `/mcp`，看 `skynet` 是否显示**已连接**；会话侧边栏也会
  显示 MCP 状态（绿点=已连接，红点=连接失败）
- **命令行**：在项目目录执行 `opencode mcp list`，看到 `skynet` 为 `✓ connected` 即成功；
  `✗ failed` 表示连接失败，跳到下方「排障」

### 2. 端到端调用（最直观）

新建会话（`/new`），直接用自然语言让模型调用 skynet 工具，例如：

```
用 skynet 工具列出当前所有服务
看看 skynet 里各个服务的 lua 内存
```

模型会调用 `skynet_list`、`skynet_mem` 等工具（工具名 = `skynet_` + 工具名），
返回 skynet 的真实输出就代表整条链路通了。也可以显式指定：`use the skynet tools to list all services`。

### 3. 后端直连验证（跳过 opencode）

如果上面都不通，先在 Linux 侧确认 MCP 进程本身能连上 skynet：

```bash
# 冒烟测试（连真实 skynet，默认 8000 端口）
/home/losophy/skynet-mcp/.venv/bin/python /home/losophy/skynet-mcp/scripts/smoke_test.py --port 8000

# 手工 HTTP 直连 debug console
printf 'POST / HTTP/1.0\r\nContent-Length: 4\r\n\r\nlist' | nc 127.0.0.1 8000
```

### 排障：连接失败（✗ failed / 工具调不通）

- **skynet 没起 / 端口不对**：确认 skynet 启动脚本里有
  `skynet.newservice("debug_console", 8000)`，且与 `SKYNET_CONSOLE_PORT` 一致
- **command 路径不对**：确认 `ls /home/losophy/skynet-mcp/.venv/bin/python` 存在；
  换机器部署时记得同步改路径
- **超时**：MCP 拉取工具默认 5 秒超时，可在 server 配置里显式加 `"timeout": 5000`（毫秒）
- 需要更详细诊断可执行 `opencode mcp debug` 查看连接与工具信息

## 常见问题

- **连接被拒绝**：确认 skynet 启动脚本里有 `skynet.newservice("debug_console", 8000)`，且端口一致。
- **端口不通**：debug console 只监听 127.0.0.1。若 opencode 与 skynet 不在同一台机器，
  参考 README「部署方式 2」走 SSH 隧道。
- **路径不一致**：配置里的 `command` 路径是 MCP 所在机器的视角，换机器部署时要同步改。
