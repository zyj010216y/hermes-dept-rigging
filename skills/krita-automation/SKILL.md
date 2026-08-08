---
name: krita-automation
description: Use when automating Krita or bridging it to agents via MCP.
---

# krita-automation

Krita 自动化与外部控制知识库（5.3.3 macOS 实测，2026-08）。

## 触发场景
- 用脚本/agent 操作 Krita（新建文档、改图层、程序化绘制、导出）
- 写 pykrita 插件或给 Krita 做 MCP 桥
- 摸某个桌面应用"有哪些 API 面"（方法论见下，Krita 是现成范例）

## 最关键的架构事实（与 Cubism 的本质差异）
Krita **没有原生远程接口**：主二进制无 QWebSocketServer、macOS 编译无 DBus（Linux 版才有 org.krita 总线）。
外部控制**必须**以 pykrita 插件形式跑在应用内，由插件自建 HTTP/WS 服务器对外。
→ 给 Krita 做 MCP 的路线 = 插件内嵌服务器 + FastMCP 桥，不能像 Cubism 那样直连端口。

## 用户工作流偏好（API 面摸底类任务）
用户要求"**先列出来，我研究一下**"：摸 API 面先出完整清单（分类：已知开放/未公开/不存在/第三方方案），
给用户研究后再动手建 MCP。不要直接开建。
- **工具组装按应用的使用功能模块**：用户明确否决"精选少量工具 + execute_python 万能口"的克制方案，
  要求按应用的菜单/面板结构分功能模块完整组装（Krita 13 模块 → 63 个插件动作 / 58 个 MCP 工具）。
  万能口可保留为兜底，但主体必须按功能模块。
- **先回答"会不会影响 codex 调用"**：用户关心 MCP 集成对 codex 的上下文/稳定性影响——用 tools/list
  实测 token 预算回答（见 krita-mcp-pattern.md 的 token 预算节），并解释分模组 + enabled=false 的解法。

## 已落地实现（krita-mcp-full 项目，2026-08 验证）
- 项目：`~/Desktop/codex项目列表/krita-mcp-full`，已注册 `~/.codex/config.toml`
  （`[mcp_servers.krita-core]` 58 工具 + `[mcp_servers.krita-live2d]` 6 工具，共用 `.venv/bin/python -m`）
- 插件 `kritamcp_full`（已装入 `~/Library/Application Support/krita/pykrita/`）：
  内嵌 HTTP JSON-RPC on 127.0.0.1:9877，13 功能模块 63 个动作
  （doc/canvas/layer/paint/sel/filter/img/px/vec/anim/res/ui/live2d + exec_python 兜底）
- live2d 模块复用用户 krita_live2d_prep 的 cleaning/export_psd/naming/preprocess 纯函数
- 待用户操作：Krita 设置 → Python 插件管理器 → 启用 "Krita MCP Full Bridge" → 重启 Krita；
  验证 `curl http://127.0.0.1:9877/ping`
- 完整实现细节（线程模型/动作注册表/HTTP 协议/验证法/坑）见 `references/krita-mcp-pattern.md`

## API 面枚举方法论（通用，Cubism/Krita 都验证过）
1. 官方文档/官方手册（先找官方发布帖，常含开发者手册链接）
2. 官方示例仓库（Live2D-Garage/CubismExternalAppPluginSamples 同类）
3. **类型桩文件 = 权威 API 清单**：Krita 的 `krita.pyi`（SIP 生成）就是完整接口面，
   比文档全；找 `*krita*.pyi` / `krita-python-libs/`（macOS 在
   `/Applications/krita.app/Contents/Frameworks/krita-python-libs/PyKrita/krita.pyi`）
4. 二进制 strings 查隐藏面（`strings <binary> | grep -iE "websocket|dbus|remote"` 判存在性）
5. **对运行中应用实测**：文档 ≠ 服务器现实（Cubism 的 SetParameterValue 单数文档有但服务器
   MethodNotFound）。以实测为准

## 已开放·官方 Python 脚本 API（46 类 / 786 方法+信号）
权威来源：`krita.pyi`（SIP 6.10 生成，1088 行）。核心类：
- `Krita`(37) 单例入口：openDocument/createDocument/action()/actions()/resources()/
  readSetting/writeSetting/notifier()/addExtension/addDockWidgetFactory
- `Document`(108) 文档：save/saveAs/exportImage/scale/rotate/crop/clone/pixelData/
  projection/lock/unlock/waitForDone/createNode+9种图层/动画帧率/guides/annotation
- `Node`(65) 图层：paintLine/Rectangle/Ellipse/Polygon/Path（程序化绘制）、
  pixelData/setPixelData/pixelDataAtTime、mergeDown/duplicate、findChildNodes
- `View`(50) 视图：brushSize/opacity/flow/rotation、eraserMode、selectedNodes
- `Window`(14)：createAction（自定义菜单项）、addView/views/dockers
- `Selection`(32) 选区：select/grow/shrink/feather/border/erode/dilate/copy/paste
- `Notifier`(12) 全局信号：imageCreated/imageSaved/imageClosed/viewCreated/windowCreated
- 图层子类 12：Group/Clone/Filter/File/Fill/VectorLayer + Filter/Selection/Transparency/
  Transform/ColorizeMask；`Shape`(25) 矢量（toSvg）；`InfoObject` 键值载体；
  Resource/Palette/Swatch/ManagedColor/Scratchpad/GuidesConfig/GridConfig/FileDialog
- 完整类表与方法计数见 `references/krita-api-inventory.md`

## 辅助 API（krita 包，krita-python-libs/krita/）
- 装饰器：`@init` / `@unload` / `@pykritaEventHandler`（插件生命周期钩子）
- 全局：`Scripter` / `Application` / `Krita` 都指向 `Krita.instance()`；
  builtins.i18n/i18nc/qDebug
- `DockWidgetFactory`（自定义停靠面板）
- **隐藏大面：插件可 import 完整 PyQt5**（QtCore/QtGui/QtWidgets/QtXml）——Qt 全 API 可编程

## 未公开·实测存在
- `pykrita` 内部模块：pykrita.qDebug()/qt_major_version()/_pluginLoaded 等事件钩子（无文档）
- `Krita.action(name)` 触发任意内置 UI 动作（数千 action ID，菜单功能的程序化入口）
- `Notifier` 信号系统；`Document.lock/unlock/tryBarrierLock/waitForDone` 线程原语
- `Node.pixelDataAtTime`（按动画帧取像素）；`Krita.getAppDataLocation/writeSetting`

## CLI（文档化）
`krita --new-image <colorspace,depth,w,h>`、`--export --export-filename`、
`--export-sequence`、`--file-layer`、`--workspace`、`--canvasonly`、`--nosplash`、
`--fullscreen`、`--template`。可 headless 批量转换。

## 第三方 MCP 方案（2026-08 现状）
- `nanayax3/krita-mcp`（活跃）：pykrita 插件内嵌 HTTP :5678 + FastMCP 桥，
  修了导出超时问题——就是"插件内嵌服务器"标准路线
- `halby24/KritaMCP`（已归档）、`lorisliaoloris/krita-mcp`（空）
- 桥接模式细节见 `references/krita-mcp-pattern.md`

## 用户本地相关
- 用户插件 `~/Library/Application Support/krita/pykrita/krita_live2d_prep/`：
  Extension + createAction + InfoObject + PyQt5 对话框 + subprocess(live2d-auto) +
  Node.pixelData 像素级 alpha 清洗/PSD 分层导出——做 MCP 插件的现成参考骨架

## 支持文件
- `references/krita-api-inventory.md` — 46 类/786 方法完整清单 + 各类要点
- `references/krita-mcp-pattern.md` — 插件内嵌服务器 + FastMCP 桥的架构与要点
