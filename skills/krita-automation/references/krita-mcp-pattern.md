# Krita MCP 桥接模式（插件内嵌服务器 + FastMCP）

## 为什么必须插件内嵌
Krita 无原生 WebSocket/DBus（macOS 实测二进制无 QWebSocketServer，Linux 才有 DBus）。
Python 脚本 API 只能跑在应用内。因此外部控制的两段式架构是唯一路线：

```
MCP Client ←stdio→ MCP Server(FastMCP, 独立进程) ←HTTP/WS→ pykrita 插件(应用内, 内嵌服务器) ←Qt主线程→ Krita
```

## 参考实现：nanayax3/krita-mcp（2026-07 活跃，25★）
- `krita-plugin/kritamcp/`（插件，含 `__init__.py`）+ `kritamcp.desktop` → 复制到
  `~/Library/Application Support/krita/pykrita/`，Settings → Python Plugin Manager 启用后重启
- 插件内嵌 HTTP 服务器 on `localhost:5678`，通过命令队列在 Krita 主线程执行绘制命令
- `server.py` 是 FastMCP 服务器，把 MCP 工具调用翻译成 HTTP 请求
- 已修常见导出超时问题（长操作异步化）
- 其他：halby24/KritaMCP（归档）、lorisliaoloris/krita-mcp（空）

## 建桥要点
1. **主线程纪律**：Qt GUI 操作必须回主线程（QTimer.singleShot(0, fn) 或信号队列），
   否则崩溃。nanayax3 的命令队列就是这个作用
2. **长操作超时**：导出/保存耗时，MCP 侧超时设置要放宽（nanayax3 的教训）
3. 插件注册：`@init` 装饰器（或 `Krita.instance().addExtension(...)`）里启动 HTTP/WS 服务器；
   `@unload` 里关闭
4. 服务器端口冲突/防火墙：默认 127.0.0.1 绑定
5. 鉴权：内嵌服务器无鉴权（仅 localhost），MCP 侧不加 token 也行，但注意 Krita 插件
   对任意本机进程开放——与 Cubism 的 token 授权机制不同，安全模型要自己定

## 与 Cubism 桥的对照（cubism-mcp-full 项目）
Cubism：编辑器原生开 22033 WebSocket + token 授权 → MCP 直接连，无插件。
Krita：无原生口 → 必须插件内嵌服务器。两条路线的选择标准：
**查二进制/文档有无原生远程接口（strings + 官方手册），有则直连，无则插件内嵌。**

## 已验证的实现（kritamcp_full 插件，2026-08 构建并通过 stub 测试）
项目 `~/Desktop/codex项目列表/krita-mcp-full`。可直接参照（协议/线程模型已验证）：

### 线程模型（关键：不阻塞 Krita UI）
```
HTTP 请求(daemon 线程) → queue.Queue[(req_id, action, params)] → QTimer(25ms) 主线程 _poll_once()
→ 执行动作 → dict 结果 + threading.Event.set() → HTTP 线程 wait(timeout) 返回 JSON
```
- `ThreadingHTTPServer(("127.0.0.1", 9877), _Handler)` 跑 `threading.Thread(daemon=True)`
- Krita Python API 只能在主线程调 → 命令经队列、QTimer 在主线程轮询执行（40fps，低延迟不抢 UI）
- 结果同步用 `threading.Event`，HTTP 侧默认 60s 超时返回 504
- 插件自启加环境变量开关 `KRITAMCP_NO_AUTOSTART=1` 跳过（外部测试 import 时需要）

### HTTP JSON-RPC 协议（POST /）
```json
{"action":"doc_new","params":{...},"id":"<uuid>","timeout":60}
→ {"ok":true,"data":{...}} 或 {"ok":false,"error":"..."}
```
GET /ping → 健康检查。未知 action → {"ok":false,"error":"unknown action: ..."}。
MCP 侧所有工具统一返回 `{"ok": bool, ...}`，应用未运行时返回
`{"ok":false,"error":"连接 Krita 失败：..."}`（友好错误，不崩）。

### 动作注册表模式
- `actions/<模块>.py` 每个定义 `ACTIONS = {...}`；`actions/__init__.py` 汇总全部 update；
  `registry.py` 是**独立转发文件** `from .actions import ACTIONS`——server 引用 `registry.ACTIONS`
- 坑：`printf '' > 文件` 或 touch 创建占位文件会**清空已有内容**（本会话 actions/__init__.py
  注册表被误清空导致 ImportError）；转发模块必须先于 server 引用写好

### 插件外 stub 验证法（Krita 未运行也能测）
- MagicMock AutoModule stub：`class _AutoModule(types.ModuleType): __getattr__ → MagicMock()`，
  注入 sys.modules 的 krita/PyQt5/QtCore/QtGui/QtWidgets/QtXml（从-import 也能过）
- 无 QTimer 环境手动轮询：后台线程循环调 `server._poll_once()` 代替 QTimer
- 注入测试动作 `registry.ACTIONS["_test_echo"] = lambda p: {...}` 后 POST 验证 HTTP→队列→执行→响应全链路
- 动作注册表断言：期望动作名集合 ⊆ registry.ACTIONS（63 个全绿）

### 其他坑
- PyQt5 `constBits()` 的 `asstring` 兼容：`hasattr(ptr,"asstring")` 否则 `setsize()+tobytes()`
- 插件文件改动后要重新 `cp -r krita_plugin/kritamcp_full ~/Library/Application Support/krita/pykrita/`
- 大操作（导出/滤镜/execute_python）MCP 侧 timeout 放宽到 120-600s

## MCP schema 体积 / codex token 预算（实测数据）
tools/list 全量注入每次请求，无按需加载——注册前先测量：
```python
# 握手后 tools/list → json.dumps(result) 字节数 → /4 ≈ tokens
```
- 实测：55 工具 ≈ 44.7KB ≈ 11.5K tokens（平均 208/工具；20 参+18 枚举的工具单个可达 740）
- 58 工具 ≈ 8.2K tokens；6 工具 ≈ 0.8K tokens
- 多 MCP 叠加会吃掉上下文 15-25% → **分模组**（krita-core 58 + krita-live2d 6 分开）
  比单一大 MCP 好；codex config 每个 `[mcp_servers.x]` 可 `enabled = false` 按需关
- 控制 schema 体积：少用大枚举、短描述、复杂可选参数用 dict 而非逐字段展开


- `mcp` 包必须 `>=1.0.0,<2.0`（2.0 重构后 `mcp.server.fastmcp` 不存在）
- stdio 模式：日志必须走 stderr，stdout 是协议通道
- 本地开发：`uv venv .venv && uv pip install --python .venv/bin/python -e .`
- stdio 握手测试：子进程起 server，发
  `initialize` → `notifications/initialized` → `tools/list` → `tools/call`（JSON-RPC 逐行）
- codex 注册：`~/.codex/config.toml` 加 `[mcp_servers.<name>]`，
  `command` = 项目 `.venv/bin/python`，`args = ["-m", "<pkg>.server"]`；
  改配置需重启 ChatGPT 应用才生效
- NO_PROXY=localhost,127.0.0.1 防代理拦截本机连接
