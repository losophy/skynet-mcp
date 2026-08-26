# 接入 opencode（Linux 内直连）

前提：已在 Linux/WSL 上装好依赖（见 README「安装」），skynet 已启动 debug console（默认 8000 端口）。
opencode 在 WSL 终端里启动（`losophy@DESKTOP-xx:~/skynet-mcp$` 这类提示符），与 MCP 跑在
同一台 Linux 上，直连 `127.0.0.1:8000`，无需任何转发。

## 方式一：项目级 opencode.json（推荐，随仓库走）

把 `examples/opencode.json` 复制到项目根目录，或直接写 `opencode.json`：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "skynet": {
      "type": "local",
      "command": ["/home/losophy/skynet-mcp/.venv/bin/python", "-m", "skynet_mcp.main", "--port", "8000"],
      "enabled": true
    }
  }
}
```

- `command` 直接是 WSL 内的 venv python——opencode 本身跑在 WSL 里，能直接 spawn 这个路径
- **必须用 `-m skynet_mcp.main` 启动，不能直接写 `skynet_mcp/main.py` 文件路径**：
  main.py 里是相对导入（`from . import tools`），作为脚本直接跑会抛
  `ImportError: attempted relative import` 崩溃退出，opencode 显示 `Connection closed`
- `--port 8000`：显式传参；如需自定义端口改这里
- 如果 `mcp` 下直接放服务器名（`skynet`）报配置无效，说明你的 opencode 版本 schema 不同，
  以 `opencode --version` 对应的结构为准（新版为 `mcp.servers.<名字>` 嵌套）

## 方式二：全局配置（所有项目生效）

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

- **`Connection closed`（MCP error -32000）**：MCP 进程启动后立刻退出。最常见原因是
  `command` 里直接写了 `skynet_mcp/main.py` 文件路径——main.py 是相对导入，必须用
  `-m skynet_mcp.main` 启动（见方式一）。手动验证：跑
  `/home/losophy/skynet-mcp/.venv/bin/python -m skynet_mcp.main --port 8000`，
  若抛 `ImportError: attempted relative import` 就是这个原因。
- **command 里用了 `wsl` 桥接，但 opencode 跑在 WSL 内**：WSL 里没有 `wsl` 这个命令
  （只有 `/mnt/c/.../wsl.exe`），opencode 会报 `Executable not found in $PATH: "wsl"`。
  opencode 跑在哪一侧，command 就用哪一侧的路径：WSL 内启动 → 直接用 venv python；
  Windows 侧启动 → 才需要 `wsl -d Ubuntu --` 桥接。
- **skynet 没起 / 端口不对**：确认 skynet 启动脚本里有
  `skynet.newservice("debug_console", 8000)`，且与 `--port` 一致。
- **venv 路径不存在**：`ls /home/losophy/skynet-mcp/.venv/bin/python` 确认。
- **超时**：MCP 拉取工具默认 5 秒超时，可在 server 配置里显式加 `"timeout": 5000`（毫秒）。
- 需要更详细诊断可执行 `opencode mcp debug` 查看连接与工具信息。
