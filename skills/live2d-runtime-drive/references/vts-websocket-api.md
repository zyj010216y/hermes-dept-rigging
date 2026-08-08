# VTS WebSocket API 关键细节（2026-08 调研，来源 DenchiSoft/VTubeStudio master README）

官方 repo：`DenchiSoft/VTubeStudio`（默认分支 **master**）。插件自由开发/发布/出售，无许可费。
Wiki（手册/插件列表）：https://github.com/DenchiSoft/VTubeStudio/wiki

## 连接

- `ws://localhost:8001`（默认，用户可在 VTS 内改端口）
- JSON 文本消息；`apiName: "VTubeStudioPublicAPI"`，`apiVersion: "1.0"`
- 前置条件：用户在 VTS 设置打开 **"Allow Plugin API access"**

## 认证流程（首次使用必做）

1. 发 `AuthenticationTokenRequest`：
```json
{"apiName":"VTubeStudioPublicAPI","apiVersion":"1.0","requestID":"MyID<64chars","messageType":"AuthenticationTokenRequest","data":{"pluginName":"My Cool Plugin","pluginDeveloper":"My Name","pluginIcon":"iVBORw0...（可选，128x128 base64 PNG/JPG）"}}
```
2. VTS 内弹窗，用户点 Allow → 响应 `AuthenticationTokenResponse.data.authenticationToken`（ASCII ≤64 字符）
3. 之后每个请求带 `AuthenticationRequest`（pluginName + authenticationToken）

## 核心消息

### InjectParameterDataRequest（参数注入 — AI 操控的核心）
```json
{"apiName":"VTubeStudioPublicAPI","apiVersion":"1.0","requestID":"SomeID","messageType":"InjectParameterDataRequest","data":{"faceFound":false,"mode":"set","parameterValues":[{"id":"FaceAngleX","value":12.31},{"id":"MyNewParamName","weight":0.8,"value":0.7}]}}
```
- `mode`: set / add / multiply
- `weight` 0~1：与面捕值混合（省略视为 1 = 全权覆盖）；典型用途：接管面捕参数时淡入避免跳变
- 值域 -1000000 ~ 1000000 浮点；参数不存在 → 错误 payload
- ⚠️ **必须 ≥1 次/秒重发**，否则参数视为 lost 回落到之前控制者（面捕/默认值）—— MCP server 需要保活循环，不能一次性写
- 自定义参数可被选为 VTS 参数映射输入，UI 平滑滑块同样适用

### ExpressionActivationRequest（表情激活）
```json
{"messageType":"ExpressionActivationRequest","data":{"expressionFile":"myExpression_1.exp3.json","fadeTime":0.5,"active":true}}
```
- 文件名必须以 `.exp3.json` 结尾；`fadeTime` 0~2s（默认 0.25），fade out 复用 fade in 时间
- 官方建议：优先用 `HotkeyTriggerRequest` 触发 ToggleExpression 热键，避免用户得到无法关闭的表情
- 先用 `ExpressionStateRequest`（可带 expressionFile 过滤）查当前表情与激活状态

### 其他常用
- `HotkeyTriggerRequest` — 热键列表先 `HotkeysInCurrentModelRequest`；`"type":"ToggleExpression"` 热键的 `file` 字段 = exp3 文件名
- `ModelLoadRequest` / `AvailableModelsRequest` / `ModelMoveRequest` / `ModelRotationRequest`
- `ArtMeshListRequest` — 返回 ArtMesh ID（非名称）+ userdata3.json 标签（空格/换行分割成多个 tag）+ ArtMesh/Layer Groups
- `ColorTintRequest` — 按 ArtMesh 改色（RGB + 混合模式 + 渐变）
- `ParameterCreationRequest` — 添加自定义追踪参数（可再被参数映射使用）
- `GetParameterValueRequest` / `ParameterListRequest` — 读当前模型全部 Live2D 参数值
- `ItemLoadRequest` 等 — 场景道具加载/控制/移动/固定到模型
- 后期特效：`PostProcessingListRequest` / `PostProcessingRequest`

### Event API
- repo `Events/` 目录 + wiki：订阅 VTS 内部事件（模型加载、热键执行、表情切换等）
- 错误码：`Files/ErrorID.cs`

## 社区 SDK（按栈选）

| 语言 | 库 | 备注 |
|---|---|---|
| JS/浏览器/Node | `Hawkbat/VTubeStudioJS` | 官方 README 收录 |
| Python | `lgc2333/coovts` | async + pydantic 校验，现代（**推荐**） |
| Python | `Genteki/pyvts` | 同步老库 |
| Rust | `walfie/vtubestudio-rs` | |
| C#/Unity | `FomTarro/VTS-Sharp` | |
| Java | `aDL1n/VTS4J` | |
| Node-RED | `eslym/node-red-contrib-vts` | |

参考实现：`cheers.hawk.bar`（Twitch 积分触发 VTS 动作的 Web 应用）、`Renpona/VTStudio-Linker-SMB1`（游戏状态驱动模型移动/变色）。
