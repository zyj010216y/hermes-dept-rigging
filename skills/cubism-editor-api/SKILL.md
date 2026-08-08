---
name: cubism-editor-api
description: Use when automating Cubism Editor (Live2D 建模/骨架/关键帧/参数) via its external API or MCP.
---

# cubism-editor-api

Cubism Editor 5.4 alpha 的外部应用集成（External Application Integration）WebSocket API 实测知识库。
覆盖：连接鉴权、全部 58 个方法的接口面、关键行为坑、MCP 封装要点。

## 触发场景
- 用代码/agent 操作 Cubism Editor（改参数、编辑模型、做 MCP）
- 遇到 "No keyform found" / "MethodNotFound" / 端口不开等错误
- 需要了解某个接口是否存在/参数是什么

## 连接与鉴权（实测）
- 端口 22033（默认），WebSocket，JSON 消息。代理会拦 localhost → 需 NO_PROXY=localhost,127.0.0.1
- 注册：`{"Version":"1.1.0","Type":"Request","Method":"RegisterPlugin","Data":{"Token":token,"Name":"app"}}`
- token 持久化在 `~/.cubism-mcp/token.txt`（复用即免弹窗授权；服务器返回新 token 时要保存）
- 授权分级：GetIsApproval(读/Allow)、GetIsEditApproval(写/Edit)，编辑操作缺 Edit 授权会报错
- **启动慢是最大的假象**：重启后 22033 要 ~60 秒才监听（Java 应用慢启动），不是"集成开关被关了"。开关是持久化的：`~/Library/Live2D/Cubism5.4alpha_Editor/.tmp/property/default_class_key/` 下 `CExternalAppSettingDialog.RemoteConnect.ser`(布尔, true=开) 与 `CExternalAppManager.ServerPort.ser`。先等 60 秒再下结论
- **启动可能卡在对话框，端口永远不开（2026-08 实测）**：等了 ~2 分钟端口仍不开 + 日志冻结在 GL 初始化（`com.live2d.graphics3d.shader.A` 的 Extensions 行）+ 进程 CPU 极低(~3%) → 有模态对话框（试用版提示等）在阻塞。用 computer_use list_windows 找标题为「确定」的窗口（Java AWT 内容不进 AX 树，看不到文字），按 Enter 即开端口。曾因没意识到对话框白等 150 秒

## 协议格式
- 请求：`{"Version":"1.1.0","Timestamp":ms,"RequestId":"hex","Type":"Request","Method":"<名称>","Data":{...}}`
- 响应 Type=Response/Error，事件 Type=Event（服务器主动推，如 Notify*）
- 错误：`Data.ErrorType` + `Data.Description`
- 响应有时双层嵌套（GetObject 返回 `Data.Data`），GetSelectedObjects 直接返回数组
- 无文档打开时 GetCurrentDocumentUID 会**挂起不返回** → 客户端必须带超时

## API 全景（共 ~58 个，全部已实测或官方手册确认）
- 基础层 23：RegisterPlugin、GetIsApproval/GetIsEditApproval、GetAPIVersion(jar发现/文档无)、GetCurrentModelUID、GetCurrentDocumentUID、GetDocuments/GetDocument、GetCurrentEditMode、GetParameters/GetParameterGroups/GetParameterValues、SetParameterValues/ClearParameterValues、GetPhysicsInfo/SetPhysicsInfo(jar发现)、SetGlobalVersion、SendCubismLog、5 个 Notify* 事件
- 编辑层 36（5.4 alpha1 官方手册）：EditBegin/EditEnd/EditSendLog/EditSendProgress/NotifyUndoCancel + 键操作 6 + 参数 8 + 选择 3(Get/Add/ClearSelectedObjects) + 结构 3 + 对象操作 10（含 Add/EditRotation/WarpDeformer、EditArtMesh、EditGlue）
- **SetParameterValue 单数在 5.4 alpha 服务器返回 MethodNotFound**（4.2 遗留文档），只有复数 SetParameterValues
- 完整清单与请求字段见 `references/api-inventory.md`

## 关键坑（每条都踩过并验证）
0. **Warp/网格顶点编辑 API 不存在（2026-08-05 三重验证，alpha1）**：官方手册 EditWarpDeformer/EditArtMesh
   字段表无任何顶点字段；50 个候选方法名（Edit*Points/Vertices/VertexPositions/MoveVertex 等）实测全部
   MethodNotFound；带 Points/Vertices/VertexPositions 调用现有 Edit 方法 → "Unknown field" 严格校验错误。
   GetObject 对 ArtMesh 只返回顶点【数量】(Vertices: 4)，无坐标。→ 顶点拖动只能 GUI/computer-use，无法走 MCP 协议。
   （codex 报 "无写 API，需 GUI 或 computer-use" 是正确的。）
   另验证 Cubism 5.1（正式版）外部 API 仅 20 个基础方法（RegisterPlugin/Get*/SetParameterValues/
   ClearParameterValues/SendCubismLog+5 Notify），全部只读+参数控制，无任何编辑方法→更无顶点编辑。
   官方 API 清单页：docs.live2d.com/en/cubism-editor-manual/external-application-integration-api-list/
1. **EditRotationDeformer/EditWarpDeformer "No keyform found"**：默认精确匹配要求**完整参数签名**——如 DefHead 的键由 ParamAngleX+Y+Z 三参数共同定义，只传 AngleX 必报错。解法：传全所有相关参数同键值，或 `is_exact_match=False` 模糊匹配。先 GetParameterKeys 看对象键绑定再写。API 只能写**已存在**的 keyform，不能凭空创建
2. **GetObjectsByParameterKeys**：请求只接受 ModelUID/ParameterId/KeyValue；**Ids 是响应字段**（第三方 cubism-mcp 传 Ids 会报 "Unknown field 'Ids'"）
3. **AddSelectedObjects / ClearSelectedObjects 必须在 EditBegin 事务内**（报 "Call editBegin is required"）；普通 Edit* 方法自动包裹即可
4. SetParameterValues 写临时缓冲，0.5 秒自动丢弃，不落盘；真正的模型修改走编辑事务
5. .cmo3 是 CAFF 私有二进制（非 ZIP），文件层面改不了
6. 反编译 Live2D_Cubism.jar 不可行：webSocket 包常量池被加密（Integer 伪造条目+无效 tag，Live2D 自带定制 JRE 才能加载），javap/strings/jadx 全废。正确情报来源 = 官方手册 + 对运行中编辑器实测

## 官方情报来源（比反编译可靠）
- 5.4 编辑 API 手册（HTML，含全部请求/响应字段）：https://cubism.live2d.com/editor-alpha/doc/manual/alpha1/en/external-api-intergration/index.html （短链 cubism.live2d.com/link/manual5_4_alpha_external-api-intergration_en）
- 基础 API 函数清单：https://docs.live2d.com/en/cubism-editor-manual/external-application-integration-api-list/
- 官方示例（ceplugin.py / CEPlugin.js）：github.com/Live2D-Garage/CubismExternalAppPluginSamples (54alpha 分支)
- 官方发布帖（含手册链接）：creatorsforum.live2d.com/t/topic/3938

## MCP 封装要点（cubism-mcp-full 项目已落地）
- 项目：`~/Desktop/codex项目列表/cubism-mcp-full`（55 个工具，覆盖全部缺口）
- **mcp 包必须 <2.0**（2.0 重构后无 mcp.server.fastmcp）；FastMCP 1.29 的 __init__ 不接受 version 参数
- **先启动监听循环再 RegisterPlugin**，否则注册响应滞留在缓冲区 → 10s 超时误报
- 日志必须走 stderr（MCP 用 stdio，stdout 是协议通道）
- 客户端 send_and_wait 统一 8s 超时（防 GetCurrentDocumentUID 挂起）；错误抛结构化异常而非裸返回
- codex 注册：`~/.codex/config.toml` 加 `[mcp_servers.xxx]`，command 指向项目 `.venv/bin/python`，args `["-m","<pkg>.server"]`；改配置需重启 ChatGPT 应用才生效
- 通用 MCP 开发细节见 `references/mcp-build-notes.md`

## Workflow（标准操作顺序）
1. Verify/launch editor; wait for port（循环 `lsof -nP -iTCP:22033 -sTCP:LISTEN` 至 ~90s；重启后端口 ~60s 才开）
2. Connect + `RegisterPlugin`，token 从 `~/.cubism-mcp/token.txt`
3. `GetDocuments` → 找 DocumentUID + ModelUID（重启后先 open .cmo3）
4. `GetDeformerStructure` / `GetParameterStructure` 学对象图 + 参数范围
5. `GetObject` 带 `Parameters:[{Id,Value}]` 读每键状态
6. Edit：`EditBegin` → `Edit*` → `EditEnd`；干跑用 `Cancel:true`；实验后必须恢复/验证真实模型状态（写入按 key 持久化！）

## Pitfalls（补充）
- `EditBegin` 报 "Unable to begin. JOGL animation is started." = 模型正在播放动画 → 先停止播放
- `EditSendLog` / `SendCubismLog`：日志确认写盘看 `~/Library/Live2D/Cubism5.4alpha_Editor/logs/log.txt`
- 反编译 Live2D_Cubism.jar 不可行（webSocket 常量池加密）→ 情报来源用官方手册 + 实测
- Cubism 自动备份到 `~/Library/Live2D/Cubism5.4alpha_Editor/backup/`（几分钟一次）→ 编辑前状态恢复源
- 系统 python 缺 websockets → 用 uv archive venv python（`~/.cache/uv/archive-v0/*/bin/python3`）

## 支持文件
- `references/api-inventory.md` — 58 方法全清单 + 关键接口请求/响应形状 + keyform 实验数据
- `references/mcp-build-notes.md` — MCP stdio 握手测试法、uv 临时环境 python 定位法
- `references/raw-protocol-notes.md` — 协议验证细节：IsExactMatch 矩阵、响应形状、测试实录（并入自 cubism-external-api）
- `scripts/cubism_probe.py` — 通用探测脚本（连接+注册+批量调用方法）
- `scripts/vertex_method_enum.py` — 方法存在性探测：候选方法名枚举（MethodNotFound vs InvalidData 判别）+ 未知字段严格校验测试（并入自 cubism-external-api）
