# 接入 opencode（HTTP 远程连接）

前提：已在 Linux/WSL 上装好依赖（见 README「安装」），skynet 已启动 debug console（默认 8000 端口）。
**MCP 服务器需独立启动**（手动或 systemd / supervisor 等进程管理器托管），opencode 通过 HTTP
远程连接，不再自动拉起子进程。

## 1. 先启动 MCP 服务器

```bash
# WSL 内启动，默认监听 127.0.0.1:8765（Windows 侧经 WSL2 localhost 转发访问）
/home/losophy/skynet-mcp/.venv/bin/python -m skynet_mcp.main
# 自定义端口：--http-port <端口>
```

确认端点可达：

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8765/mcp
# 返回 4xx/405（缺 MCP 请求头）即代表服务在跑；连接被拒说明没启动
```

## 2. 配置 opencode（type: remote）

### 方式一：项目级 opencode.json（推荐，随仓库走）

把 `examples/opencode.json` 复制到项目根目录，或直接写 `opencode.json`：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "skynet": {
      "type": "remote",
      "url": "http://127.0.0.1:8765/mcp",
      "enabled": true
    }
  }
}
```

- `url` 指向 MCP 服务器的 streamable-http 端点（与 skynet debug console 的 8000 端口不同）
- opencode 跑在哪一侧，`url` 就用哪一侧能访问的地址：WSL 内启动直接写
  `http://127.0.0.1:8765/mcp`；Windows 侧启动经 WSL2 localhost 转发也能访问同一地址
- 如果 `mcp` 下直接放服务器名（`skynet`）报配置无效，说明你的 opencode 版本 schema 不同，
  以 `opencode --version` 对应的结构为准（新版为 `mcp.servers.<名字>` 嵌套）

### 方式二：全局配置（所有项目生效）

写入 `~/.config/opencode/opencode.json`，内容同上。

## 在 opencode 里测试 MCP

### 1. 确认连接状态

改完配置后**重启 opencode**，然后二选一确认：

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

> 覆盖全部 32 个工具的可复制测试提示词见同目录 `mcp-test-prompts.md`，
> 按 A（只读全局）→ B（只读单服务）→ C（启动/操作）→ D（危险）顺序测试。

### 3. 后端直连验证（跳过 opencode）

如果上面都不通，先在 WSL 里确认 MCP 进程本身能连上 skynet：

```bash
# 冒烟测试（连真实 skynet，默认 8000 端口）
/home/losophy/skynet-mcp/.venv/bin/python /home/losophy/skynet-mcp/scripts/smoke_test.py --port 8000

# 手工 HTTP 直连 debug console
printf 'POST / HTTP/1.0\r\nContent-Length: 4\r\n\r\nlist' | nc 127.0.0.1 8000
```

### 排障：连接失败（✗ failed / 工具调不通）

- **`Connection refused` / `fetch failed`**：MCP 服务器没在运行。先按上文「1. 先启动
  MCP 服务器」启动进程，`curl http://127.0.0.1:8765/mcp` 确认端点可达，再重启 opencode
- **`url` 端口写错**：MCP 端点默认 `8765`，与 skynet console 端口（8000）不同；确认启动命令的
  `--http-port` 与配置里 `url` 的端口一致
- **skynet 没起 / 端口不对**：确认 skynet 启动脚本里有
  `skynet.newservice("debug_console", 8000)`，且 MCP 启动参数 `--port` 与之一致
- **Windows 侧连不上 WSL**：WSL2 localhost 转发只对监听 `127.0.0.1` 的进程生效，
  确认 MCP 已在 WSL 内启动；仍不通可改用 `--http-host 0.0.0.0`（注意防火墙与网络可信边界）
- **超时**：MCP 拉取工具默认 5 秒超时，可在 server 配置里显式加 `"timeout": 5000`（毫秒）
- 需要更详细诊断可执行 `opencode mcp debug` 查看连接与工具信息
