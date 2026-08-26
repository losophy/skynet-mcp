# 接入 opencode（MCP 跑在 WSL/Linux 内）

前提：已在 WSL 内装好依赖（见 README「安装」），skynet 已启动 debug console（默认 8000 端口）。

> **先确认你的 opencode 跑在哪**：
> - **Windows 侧**（`npm i -g opencode-ai` 装的、在 PowerShell 里启动）→ 用下面的 **wsl.exe 桥接**配置
> - **Linux/WSL 内**（在 WSL 终端里启动）→ 直接用 WSL 内路径，见「方式三」
>
> 判断方法：`where.exe opencode`（Windows）输出 `C:\Users\...\opencode.cmd` 即在 Windows 侧；
> 在 WSL 终端里 `which opencode` 能找到才是在 Linux 内。

## 方式一：项目级 opencode.json（推荐，opencode 在 Windows 侧）

把 `examples/opencode.json` 复制到项目根目录，或直接写 `opencode.json`：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "skynet": {
      "type": "local",
      "command": [
        "wsl", "-d", "Ubuntu", "--",
        "/home/losophy/skynet-mcp/.venv/bin/python",
        "/home/losophy/skynet-mcp/skynet_mcp/main.py",
        "--port", "8000"
      ],
      "enabled": true
    }
  }
}
```

- `wsl -d Ubuntu --`：从 Windows 侧把命令桥接进 WSL 执行（MCP 进程实际跑在 WSL 里，与 skynet 同机，直连 `127.0.0.1:8000`）
- `--port 8000`：显式传参，不依赖环境变量跨 WSL 传递；如需自定义端口改这里
- 如果 `-d Ubuntu` 与你的发行版名不符，先 `wsl -l -v` 确认

## 方式二：全局配置（所有项目生效）

写入 Windows 的 `%USERPROFILE%\.config\opencode\opencode.json`（或 Linux 的 `~/.config/opencode/opencode.json`），内容同上。

## 方式三：opencode 本身就跑在 WSL/Linux 内

直接用 WSL 内的 venv python，不需要 wsl.exe：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "skynet": {
      "type": "local",
      "command": ["/home/losophy/skynet-mcp/.venv/bin/python", "/home/losophy/skynet-mcp/skynet_mcp/main.py", "--port", "8000"],
      "enabled": true
    }
  }
}
```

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

### 3. 后端直连验证（跳过 opencode）

如果上面都不通，先在 WSL 里确认 MCP 进程本身能连上 skynet：

```bash
# 冒烟测试（连真实 skynet，默认 8000 端口）
/home/losophy/skynet-mcp/.venv/bin/python /home/losophy/skynet-mcp/scripts/smoke_test.py --port 8000

# 手工 HTTP 直连 debug console
printf 'POST / HTTP/1.0\r\nContent-Length: 4\r\n\r\nlist' | nc 127.0.0.1 8000
```

### 排障：连接失败（✗ failed / 工具调不通）

- **opencode 在 Windows 侧、command 却用 Linux 路径**（最常见）：Windows 无法 spawn
  `/home/...` 这类路径，必然 failed。改用方式一的 `wsl -d Ubuntu --` 桥接。
  判断：`where.exe opencode` 输出 `opencode.cmd` 就是在 Windows 侧。
- **wsl 发行版名不对**：`wsl -l -v` 查看实际名称，把 `-d Ubuntu` 换掉。
- **skynet 没起 / 端口不对**：确认 skynet 启动脚本里有
  `skynet.newservice("debug_console", 8000)`，且与 `--port` 一致。
- **venv 路径不存在**：`ls /home/losophy/skynet-mcp/.venv/bin/python` 确认。
- **超时**：MCP 拉取工具默认 5 秒超时，可在 server 配置里显式加 `"timeout": 5000`（毫秒）。
- 需要更详细诊断可执行 `opencode mcp debug` 查看连接与工具信息。
