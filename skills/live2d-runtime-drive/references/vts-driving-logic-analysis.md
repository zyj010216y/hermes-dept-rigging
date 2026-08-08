# VTS 驱动逻辑拆解报告

> 来源：DenchiSoft/VTubeStudio master 分支 README + Events/ + 社区 SDK（VTubeStudioJS / coovts / pyvts）
> 产出日期：2026-08-08
> 目标：为 U-NO AI 驱动皮套提供「黄金标准参照」——VTS 真人主播是怎么驱动皮套的

---

## 一、API 通信模型总览

### 1.1 连接与协议
- **端点**：`ws://localhost:8001`（用户可改端口）
- **协议**：WebSocket，JSON 文本消息（也接受 UTF-8 binary）
- **消息头**：每个请求必带 `"apiName": "VTubeStudioPublicAPI"` + `"apiVersion": "1.0"`
- **请求标识**：`requestID`（1~64 ASCII 字符），可选但推荐，用于日志追踪和响应匹配
- **服务发现**：UDP 47779 端口每 2 秒广播一次 API 状态（含 instanceID、port、windowTitle）

### 1.2 认证生命周期
```
首次 → AuthenticationTokenRequest(pluginName, pluginDeveloper, pluginIcon?)
     → VTS 弹窗用户点 Allow
     → 拿到 authenticationToken（ASCII ≤64）
     → 之后每个请求带 AuthenticationRequest(pluginName, authenticationToken)
```
- Token 撤销 = 该插件创建的所有自定义参数也被删除
- 同名插件重复请求 token = 返回已有 token（不重复创建）

### 1.3 API 权限系统
- 某些高危操作（如加载自定义图片 Item）需要额外**权限请求**
- 类似 iOS/Android 权限：插件发请求 → VTS 弹窗解释 → 用户授予/拒绝
- 权限粒度：`LoadCustomImagesAsItems` 等

---

## 二、参数注入生命周期（核心中的核心）

### 2.1 InjectParameterDataRequest —— AI 操控的主通道

```json
{
  "messageType": "InjectParameterDataRequest",
  "data": {
    "faceFound": false,
    "mode": "set",
    "parameterValues": [
      {"id": "FaceAngleX", "value": 12.31},
      {"id": "MyCustomParam", "weight": 0.8, "value": 0.7}
    ]
  }
}
```

### 2.2 三种注入模式

| 模式 | 行为 | 适用场景 |
|------|------|----------|
| **`set`**（默认） | 独占写入：**同一参数同一时刻只能有一个 set 插件**；覆盖面捕值 | AI 完全接管某参数 |
| **`add`** | 叠加写入：多插件可同时 add 同一参数；不使用 weight | bonk/投掷类效果 |
| **`multiply`** | 乘法混合 | 高级场景（文档提及但细节少） |

### 2.3 Weight 混合机制
- `weight`：0~1 浮点，省略视为 1
- 用途：**接管面捕参数时的平滑过渡**
  - weight=1：立即接管（硬切）
  - weight=0.5：50% 面捕 + 50% API（混合控制）
  - weight 从 0→1 渐变：平滑淡入接管，避免画面跳变
- 只有 `set` 模式使用 weight；`add` 模式忽略 weight

### 2.4 保活机制 —— ⚠️ 关键设计约束

```
参数注入必须 ≥1 次/秒重发
↓ 不重发 ↓
参数被视为 "lost"
↓
回落到之前控制者（面捕/默认值）
```

**设计含义**：
- 这不是一次性写入，而是**持续驱动循环**
- 插件断连 = 所有注入参数立即回落
- MCP server 设计必须有保活定时器（参考 U-NO 的 ParameterArbitrator 每帧 step()）
- 最佳实践：注入频率 30~60 FPS（与渲染帧同步），至少 1 FPS

### 2.5 参数值域
- 浮点数范围：`-1000000` ~ `1000000`
- 参数不存在 → 返回错误 payload
- 自定义参数（`ParameterCreationRequest` 创建）：min/max 是**映射建议范围**，不是硬限

### 2.6 面捕状态控制
- `"faceFound": true`：告诉 VTS "用户脸找到了"，抑制 tracking-lost 动画
- `"faceFound": false`（默认）：正常面捕状态
- AI 完全接管场景应设 `faceFound: true`，否则切表情/动作时可能触发失焦待机动画

### 2.7 完整生命周期模型

```
┌─────────────────────────────────────────────────┐
│                   AI 插件层                       │
│  LLM 决策 → 参数值计算 → 注入请求构造             │
└──────────────────┬──────────────────────────────┘
                   │ InjectParameterDataRequest
                   ▼
┌─────────────────────────────────────────────────┐
│              VTS 参数混合层                       │
│  set 模式：独占覆盖面捕值                         │
│  weight 混合：API 值 × weight + 面捕值 × (1-w)   │
│  add 模式：叠加到当前值                           │
└──────────────────┬──────────────────────────────┘
                   │ 混合后参数值
                   ▼
┌─────────────────────────────────────────────────┐
│            Live2D 参数映射层                      │
│  参数值 → 模型 ArtMesh 变形/显示                  │
│  UI 平滑滑块 → 额外平滑处理                       │
└─────────────────────────────────────────────────┘

保活循环：每秒至少重发一次 → 否则 lost → 回落面捕/默认
```

---

## 三、表情激活机制

### 3.1 两种激活路径

| 路径 | API | 推荐度 | 区别 |
|------|-----|--------|------|
| **直接激活** | `ExpressionActivationRequest` | ⚠️ 谨慎使用 | 直接控制表情 on/off，用户可能无法关闭 |
| **热键触发** | `HotkeyTriggerRequest`（type=ToggleExpression） | ✅ 推荐 | 走 VTS 热键系统，用户可配键盘快捷键关闭 |

### 3.2 ExpressionActivationRequest

```json
{
  "messageType": "ExpressionActivationRequest",
  "data": {
    "expressionFile": "myExpression_1.exp3.json",
    "fadeTime": 0.5,
    "active": true
  }
}
```

**关键参数**：
- `expressionFile`：必须以 `.exp3.json` 结尾
- `fadeTime`：0~2 秒（默认 0.25），**仅 fade-in 时可设**
  - ⚠️ **fade-out 复用 fade-in 的时间**——无法单独设 fade-out 时长
  - 这是 VTS 动画系统的限制
- `active`：true=激活 / false=关闭

### 3.3 ExpressionStateRequest —— 查询当前表情状态

```json
{
  "messageType": "ExpressionStateRequest",
  "data": {
    "details": true,
    "expressionFile": "optional_filter.exp3.json"
  }
}
```

返回信息：
- `active`：是否激活
- `deactivateWhenKeyIsLetGo`：热键松开时自动关闭
- `autoDeactivateAfterSeconds`：定时自动关闭
- `secondsRemaining`：剩余自动关闭时间
- `usedInHotkeys`：关联的热键列表
- `parameters`：exp3 内的参数列表（ID + 目标值）

### 3.4 exp3 文件结构（VTS 惯例）
```json
{
  "Parameters": [
    {"Id": "Param71", "Value": 1, "Blend": "Add"}
  ]
}
```
- VTS 皮套惯例：**一个表情热键 = 一个单参数 exp3 文件**
- 多参数联动的 exp3 存在但少见（通常来自 Cubism Editor 制作）
- Blend 模式：`Add`（叠加到默认值）、`Multiply`（乘法）、`Overwrite`（覆盖）

---

## 四、热键触发机制

### 4.1 HotkeyTriggerRequest

```json
{
  "messageType": "HotkeyTriggerRequest",
  "data": {
    "hotkeyID": "HotkeyNameOrUniqueId",
    "itemInstanceID": ""
  }
}
```

### 4.2 热键类型（HotkeyActions）

| 类型 | 功能 | file 字段 |
|------|------|-----------|
| `ToggleExpression` | 切换表情 | `*.exp3.json` 文件名 |
| `TriggerAnimation` | 触发动作 | `*.motion3.json` 文件名 |
| `ChangeVTSModel` | 切换模型 | `*.vtube.json` 文件名 |
| `ChangeIdleAnimation` | 切换待机动画 | 动画文件名 |
| `MoveModel` | 移动模型 | 空 |
| `ChangeBackground` | 切换背景 | 背景名 |
| `RemoveAllExpressions` | 移除所有表情 | 空 |
| 其他... | 可扩展 | - |

### 4.3 热键执行限制
- **冷却期**：同一热键每 5 帧只能触发一次
- **队列机制**：快速发送不同热键 → 排入队列（容量 32）→ 每 5 帧执行一个
- 队列满 + 继续发送 → 错误
- 可通过名称（大小写不敏感）或唯一 ID 触发
- 同名热键 → 只触发第一个（按 UI 显示顺序）

### 4.4 热键 vs 直接触发的选择

```
AI 驱动皮套推荐路径：
1. 先 HotkeysInCurrentModelRequest 获取可用热键列表
2. 热键存在 → 用 HotkeyTriggerRequest（安全，用户可控）
3. 热键不存在 → 用 ExpressionActivationRequest（直接控制）
4. 两者都不可用 → 用 InjectParameterDataRequest（裸参数注入）
```

---

## 五、道具与 ArtMesh 控制

### 5.1 ArtMesh 系统

**ArtMeshListRequest** → 返回：
- `artMeshNames`：ArtMesh ID 列表（由 Live2D Editor 唯一约束）
- `artMeshTags`：UserData 字段解析的标签（空格/换行分割）
- `artMeshGroups`：ArtMesh/Layer Groups（ID + 名称 + 成员列表）

**ColorTintRequest** → ArtMesh 染色：
```json
{
  "messageType": "ColorTintRequest",
  "data": {
    "colorTint": {"colorR": 255, "colorG": 150, "colorB": 0, "colorA": 255, "mixWithSceneLightingColor": 1},
    "artMeshMatcher": {
      "tintAll": false,
      "artMeshNumber": [1, 3, 5],
      "nameExact": ["eye_white_left", "eye_white_right"],
      "nameContains": ["mouth"],
      "tagContains": ["MyTag"],
      "artMeshGroupIDExact": ["5c1dc47c..."]
    }
  }
}
```
- 匹配规则：名称精确/包含、标签精确/包含、序号、Group ID
- **只能变暗不能变白**（RGB 255=无效果，0=全黑）
- 断连时自动重置所有染色 ArtMesh
- 多插件冲突：最近一次请求的颜色覆盖之前

### 5.2 场景道具（Items）系统

#### 加载道具
```json
{
  "messageType": "ItemLoadRequest",
  "data": {
    "fileName": "some_item.jpg",
    "positionX": 0, "positionY": 0.5,
    "size": 0.33, "rotation": 90,
    "fadeTime": 0.5,
    "order": 4,
    "unloadWhenPluginDisconnects": true,
    "customDataBase64": ""  // 可选：base64 编码的 PNG/JPG/GIF
  }
}
```
- 道具类型：PNG / JPG / GIF / AnimationFolder / Live2D
- 坐标系：positionX/Y 范围 -1000~1000（-1/1 ≈ 屏幕边缘）
- 尺寸：0~1（0.32 ≈ 用户手动加载的默认大小）
- fadeTime：0~2 秒（淡入淡出）
- `unloadWhenPluginDisconnects: true`：防道具泄漏

#### 控制道具动画
- `ItemAnimationControlRequest`：帧率 / 跳帧 / 亮度 / 透明度 / 播放/暂停 / auto-stop 帧
- 不支持 Live2D Item 的动画控制

#### 移动道具
- `ItemMoveRequest`：位置/尺寸/旋转/排序/翻转
- `timeInSeconds`：0=即时，>0=渐变移动（0~30 秒）
- 渐变模式：`linear` / `easeIn` / `easeOut` / `easeBoth` / `overshoot` / `zip`

#### 固定道具到模型
- `ItemPinRequest`：把道具钉到模型 ArtMesh 上
- 三种定位方式：`Provided`（精确三角形重心坐标）/ `Center`（ArtMesh 中心）/ `Random`
- 角度相对参考：`RelativeToWorld` / `RelativeToModel` / `RelativeToCurrentItemRotation`

#### 层级排序
- `ItemSortRequest`：控制道具在模型图层间的前后位置
- 可拆分 Live2D Item 为前后两部分分别插入

---

## 六、其他驱动能力

### 6.1 物理系统控制
- `GetCurrentModelPhysicsRequest`：读取物理参数（风力/强度/物理组倍率）
- `SetCurrentModelPhysicsRequest`：临时覆盖物理参数
  - overrideSeconds：0.5~5 秒（超时自动取消覆盖）
  - 独占控制：一个插件接管后其他插件不能用

### 6.2 后期特效（Post-Processing）
- `PostProcessingListRequest`：获取 250+ 特效配置项
- `PostProcessingUpdateRequest`：设置特效参数
  - fadeTime：0~2 秒渐变
  - 可加载预设或逐项设置
  - 不适合高频更新（优化为低频配置）

### 6.3 模型控制
- `ModelLoadRequest`：加载模型（通过 ID）
- `ModelMoveRequest` / `ModelRotationRequest`：移动/旋转模型
- `AvailableModelsRequest`：列出所有可用模型

### 6.4 自定义参数
- `ParameterCreationRequest`：创建自定义追踪参数
  - 全局限 300 个，每插件限 100 个
  - 参数名：4~32 字符，字母数字，无空格
  - min/max 是映射建议值，不是硬限
- 创建后可被 VTS 参数映射系统使用

---

## 七、Event API（事件订阅）

通过 `EventSubscriptionRequest` 订阅 VTS 内部事件：

| 事件 | 触发时机 |
|------|----------|
| `ModelLoadedEvent` | 模型加载/卸载 |
| `TrackingStatusChangedEvent` | 面部/手部追踪状态变化 |
| `BackgroundChangedEvent` | 背景切换 |
| `ModelConfigModifiedEvent` | 模型配置被修改 |
| `ModelMovedEvent` | 模型移动/缩放/旋转 |
| `HotkeyTriggeredEvent` | 热键被触发 |
| `ModelClickedEvent` | 模型被点击（含可用的 pin 坐标） |
| `ItemEvent` | 道具加载/卸载/动画事件 |
| `PostProcessingEvent` | 后期特效变化 |

- 订阅后自动推送；断连时自动取消所有订阅
- 可传 config 过滤（如 ModelLoadedEvent 可按 modelID 过滤）

---

## 八、社区 SDK 封装对比

| SDK | 语言 | 设计 | 特点 | 适用 |
|-----|------|------|------|------|
| **VTubeStudioJS** | JS/TS | `ApiClient` 类，自动重连+认证 | Node/浏览器通用，零依赖 | Web 应用、MCP server |
| **coovts** | Python | `Plugin` 类 + async + Pydantic | 类型安全、事件装饰器、自动重连 | **推荐**：Python MCP server |
| **pyvts** | Python | 同步式 `vts()` 实例 | 简单但老式 | 快速原型 |
| **VTS-Sharp** | C# | Unity 库 | 面向 Unity 插件 | Unity 集成 |
| **vtubestudio-rs** | Rust | async | 高性能 | Rust 生态 |

### coovts 关键模式（推荐参考）
```python
plugin = Plugin("PluginName", "DeveloperName", icon_path, authentication_token=token)
await plugin.connect()

# 调用 API
await plugin.call_api(api.InjectParameterDataRequest(...))

# 事件处理
@plugin.handle_event(event.ModelMovedEventData)
async def _(data): ...

# 生命周期钩子
@plugin.on_connected / on_authenticated / on_connection_closed
```

---

## 九、对 U-NO AI 驱动的关键启示

### 9.1 必须实现的 VTS 等价能力

| VTS 能力 | U-NO 现状 | 差距 |
|----------|-----------|------|
| 参数注入 + 保活循环 | ✅ ParameterArbitrator 每帧 step() | 已对齐 |
| 表情 fade in/out | ✅ expression-controller 渐变插值 | 已对齐（2026-08-08 修复） |
| 热键触发 | ✅ store.set(name, 1) + autoReset 3s | 语义等价 |
| 道具显隐（模型内 ArtMesh） | ✅ ParamNN 参数驱动 | 已对齐 |
| ArtMesh 染色 | ❌ 未实现 | 需要 ColorTint 等价 |
| 场景道具加载/移动 | ❌ 未实现（U-NO 无场景道具系统） | 低优先级 |
| 物理系统覆盖 | ❌ 未实现 | 低优先级 |
| 后期特效 | ❌ 未实现 | 低优先级 |
| Event 订阅 | 部分（BroadcastChannel） | 无 WebSocket 事件流 |

### 9.2 VTS 保活机制的本质
- VTS 的保活 = **插件断连 = 参数回落**（安全设计）
- U-NO 的等价 = **store 值变化 → 渲染循环每帧写 coreModel**（Pixi Ticker 驱动）
- 关键区别：VTS 是「不重发就回落」，U-NO 是「store 值不变就维持」
- U-NO 的 autoReset 3s 是**额外的业务逻辑**，不是保活——保活是渲染循环本身

### 9.3 表情激活 vs 热键触发的设计哲学
- VTS 推荐热键而非直接激活：**用户可控性**
  - 热键 → 用户可在 VTS UI 关闭
  - 直接激活 → 表情卡住用户无法关闭（除非插件主动关闭）
- U-NO 的 autoReset 3s 解决了这个问题：即使 AI 不主动关闭，3 秒后自动复位
- 这是 AI 驱动 vs 真人驱动的关键差异：AI 需要**确定性的自动复位**

### 9.4 fadeTime 的设计约束
- VTS：fadeTime 0~2s，fade-out 复用 fade-in 时间（不能单独设）
- U-NO：fadeIn/fadeOut 分别可配（更灵活，但不完全对齐 VTS）
- 实际建议：fadeIn=500ms，fadeOut=500ms（对齐 VTS 默认 0.25s+系统平滑）

---

## 十、API 消息结构速查

### 通用请求格式
```json
{
  "apiName": "VTubeStudioPublicAPI",
  "apiVersion": "1.0",
  "requestID": "UniqueID",
  "messageType": "<RequestType>",
  "data": { ... }
}
```

### 通用响应格式
```json
{
  "apiName": "VTubeStudioPublicAPI",
  "apiVersion": "1.0",
  "timestamp": 1625405710728,
  "requestID": "MatchingID",
  "messageType": "<ResponseType>",
  "data": { ... }
}
```

### 错误处理
- 错误码定义：`Files/ErrorID.cs`
- 事件相关错误：offset 100000
- 常见错误：`APIPluginNotAuthenticated` / `ParameterNotFound` / `HotkeyCooldownNotOver` / `ModelNotLoaded`

### 关键约束汇总
| 约束 | 值 |
|------|-----|
| requestID 长度 | 1~64 ASCII |
| 参数值范围 | -1000000 ~ 1000000 |
| 自定义参数名 | 4~32 字符，字母数字 |
| 全局自定义参数上限 | 300 |
| 每插件自定义参数上限 | 100 |
| 热键冷却 | 每 5 帧 1 次 |
| 热键队列容量 | 32 |
| 参数注入保活 | ≥1 次/秒 |
| fadeTime 范围 | 0~2 秒 |
| 物理覆盖计时器 | 0.5~5 秒 |
| Item 位置范围 | -1000 ~ 1000 |
| Item 尺寸范围 | 0 ~ 1 |
| Item fadeTime | 0~2 秒 |
| 移动渐变时间 | 0~30 秒 |
| Item 数量上限 | 60 |
| NDI 配置冷却 | 3 秒 |
| 自定义图片尺寸 | 64~2048 px |
| 自定义图片大小 | <5 MB |
| GIF 帧数 | 1~1024 |
