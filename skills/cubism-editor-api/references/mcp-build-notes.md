# MCP 服务器开发通用笔记（2026-08 实测）

## mcp 包版本陷阱
- **mcp>=2.0 重构后没有 `mcp.server.fastmcp`**，FastMCP 迁移到别处。cubism-mcp 用的是 1.29.0。
- 新项目 pyproject 里锁 `mcp>=1.0.0,<2.0`。
- FastMCP 1.29 的 `__init__(name)` **不接受 version 参数**（serverInfo 里的 version 显示 mcp 库版本，不必纠结）。
- 安装后先验证 `from mcp.server.fastmcp import FastMCP` 再继续写。

## 客户端-服务器时序坑（WebSocket 类协议通用）
- **先启动监听循环，再发注册/握手请求**。若先发请求后启动监听，响应滞留在 socket 缓冲区，
  注册等待会超时误报。顺序：connect → spawn listen loop → register → 等 isRegistered。
- 每个请求用独立 RequestId（uuid4().hex），响应按 RequestId 匹配；事件按 Method 分发。
- 服务器可能对"无上下文"的查询挂起（Cubism 的 GetCurrentDocumentUID 无文档时永不返回）
  → send_and_wait 统一超时（8s），超时转结构化错误。

## MCP stdio 握手测试（无需 MCP 客户端即可验证）
```python
# subprocess 起服务器，stdin/stdout 是协议通道，stderr 是日志
send({"jsonrpc":"2.0","id":1,"method":"initialize",
      "params":{"protocolVersion":"2024-11-05","capabilities":{},
                "clientInfo":{"name":"test","version":"0.0.1"}}})
# → 断言 result.serverInfo.name
send({"jsonrpc":"2.0","method":"notifications/initialized","params":{}})
send({"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}})
# → result.tools 数组，断言缺口工具集合 ⊆ tools
send({"jsonrpc":"2.0","id":3,"method":"tools/call",
      "params":{"name":"<tool>","arguments":{...}}})
# → result.content[].text
```
用 select.select 带超时读 stdout；MCP 日志必须写 stderr，否则污染协议流。

## uv / uvx 环境定位
- `uv tool uvx --from git+... <pkg>` 的临时环境在 `~/.cache/uv/archive-v0/<hash>/bin/python`，
  进程本身是 uv 启动器，真正的 python 是子进程。从运行中进程找：`lsof -p <pid>` 或
  `find ~/.cache/uv/archive-v0 -maxdepth 5 -type d -name site-packages` 找含目标包的那个。
- 本地 MCP 项目：`uv venv .venv && uv pip install --python .venv/bin/python -e .`，
  然后 codex/客户端配置直接用 `.venv/bin/python -m <pkg>.server`（editable 安装让包可导入）。

## MCP schema 体积 / codex token 预算（实测数据）
tools/list 全量注入每次请求，无按需加载——注册前先测量：
```python
# 握手后 tools/list → len(json.dumps(result).encode()) → 字节数/4 ≈ tokens
```
- 实测：55 工具 ≈ 44.7KB ≈ 11.5K tokens（平均 208/工具；20 参+18 枚举的工具单个可达 740）
- 58 工具 ≈ 8.2K tokens；6 工具 ≈ 0.8K tokens
- 多 MCP 叠加会吃掉上下文窗口 15-25% → **分模组**比单一大 MCP 好；
  codex config 每个 `[mcp_servers.x]` 可 `enabled = false` 按需关闭
- 控制 schema 体积：少用大枚举、短描述、复杂可选参数用 dict 而非逐字段展开

## codex（ChatGPT 应用）注册 MCP
- 配置在 `~/.codex/config.toml`：`[mcp_servers.<name>]` + `command`/`args`。
- 改配置后**必须重启 ChatGPT 应用**才生效（无法命令行验证应用侧）。
- 注意：同一 MCP 被多次拉起会产生多个实例（都连同一后端，token 共享，无碍但冗余）。
