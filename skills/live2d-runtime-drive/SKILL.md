---
name: live2d-runtime-drive
description: 触发：VTS/AI 操作皮套/参数注入/表情控制。Live2D 运行时驱动与 WebSocket 口型同步。
---

# Live2D 运行时驱动与 AI 操控

## 定位（与相邻技能互斥）

本技能覆盖 **运行时驱动**：渲染/直播/面捕/参数注入/表情控制/LLM 工具层。
**不覆盖**：Editor 建模（→ `cubism-editor-api` / 归档 `aigc:live2d`）、文件级 motion3.json 动作设计（→ 归档 `aigc:live2d-motion`）、Web 动效（→ `aigc:motion`）。

## 两条路线总览

| 路线 | 适用 | 要点 |
|---|---|---|
| **A. VTS 桥接** | 直播场景，最快出活 | LLM → VTS MCP server → `ws://localhost:8001` → VTS 渲染+面捕+直播 |
| **B. 改 U-NO** | 深度定制 | `~/Desktop/U-NO` 的 stage-ui-live2d 已是 AI 驱动皮套成品，但绑 Electron 运行时 |

## VTS WebSocket API 速查

- 端点 `ws://localhost:8001`（用户可在 VTS 内改端口），JSON 文本消息，`apiName: VTubeStudioPublicAPI` v1.0
- **认证**：`AuthenticationTokenRequest`（pluginName/pluginDeveloper/可选 128x128 base64 图标）→ VTS 内弹窗用户点 Allow → 拿 token（≤64 ASCII）→ 之后每个请求带 `AuthenticationRequest`
- **核心消息**：`InjectParameterDataRequest`（参数注入，set/add/multiply + weight 混合）、`ExpressionActivationRequest`、`HotkeyTriggerRequest`、`ModelLoadRequest`、`ArtMeshListRequest`+`ColorTintRequest`、`ParameterCreationRequest`（自定义参数）、Event API（订阅模型加载/热键事件）
- ⚠️ **心跳保活坑**：API 注入的参数必须 **≥1 次/秒重发**，否则视为 lost 回落面捕/默认值 → 需要持续驱动循环（参考 U-NO 仲裁器设计），不能一次性写
- ⚠️ 表情**建议走热键而非直接激活**（防用户卡死无法关闭）；`fadeTime` 0~2s，fade out 复用 fade in 时间
- 官方 repo：`DenchiSoft/VTubeStudio`（**master** 分支，不是 main）；插件可自由开发/发布/出售，无许可费
- SDK：`VTubeStudioJS`(JS/浏览器)、`coovts`(Python async+pydantic，**推荐**) / `pyvts`(Python sync)、`vtubestudio-rs`、`VTS-Sharp`、`VTS4J`

消息格式细节 → `references/vts-websocket-api.md`
**VTS 驱动逻辑完整拆解** → `references/vts-driving-logic-analysis.md`（参数注入生命周期、表情激活 vs 热键、道具/ArtMesh 控制、保活机制、API 约束速查、对 U-NO 的启示）

## U-NO (AIRI) 驱动架构借鉴（`~/Desktop/U-NO/packages/stage-ui-live2d`）

| 层 | 关键文件 | 借鉴点 |
|---|---|---|
| 参数层 | `stores/model-parameters.ts` | 标准 Live2D 参数集 + Pinia store + BroadcastChannel 跨进程同步 |
| 驱动内核 | `composables/live2d/driver/character-driver.ts` | `writeParameter` → **ParameterArbitrator 多写入方仲裁** → 每帧 `step()` 合并落盘；`playMotion` 语义候选链 + fallback + degraded 降级 |
| 语义桥 | `composables/live2d/emotion-expression-bindings.ts` | 官方情绪(happy/sad/angry/surprised…)↔ 皮套表情名，按模型作用域持久化，关键词启发式+人工覆盖 —— **LLM 说情绪不用记参数 ID** |
| LLM 工具层 | `tools/expression-tools.ts` | `@xsai/tool` + zod：expression_set/get/toggle/save_defaults，返回 JSON 快照给 LLM |
| 生命感插件 | `composables/live2d/plugins/` | blink / breathing / gaze / head-sway / emotion-modulation —— 让皮套不像遥控木偶 |
| 口型 | `packages/model-driver-lipsync` | wlipsync → AEIOU 元音映射 + 包络跟随器（attack 40ms / release 120ms） |

架构细节与文件路径 → `references/uno-driver-architecture.md`

## MCP 化建议（路线 A）

- 工具面：`expression_set/get`、`inject_parameter`（**带保活循环**）、`trigger_hotkey`、`load_model`、`artmesh_tint`
- 给 LLM 暴露**情绪/动作意图**而非裸参数（抄 U-NO 语义桥）
- Python 封装选 `coovts`（async + pydantic 校验）优先于 `pyvts`（sync 老库）

## 流程约定

1. 先出 **MCP server 设计清单**（工具列表/认证流程/心跳保活方案）给用户研究 —— 用户偏好"先完整清单/方案再定方向"
2. 方向定了直接执行，不再反复确认
3. **角色表情/动作验收测试：逐个触发 + 截图 + 用户确认**（2026-08-08 实测）：用户要求「由你调用，我一个一个确认」。节奏：触发一个表情（`store.set(name, 1)`）→ `Page.captureScreenshot` → 用户看截图确认 → 下一个；触发间用 `set(name, 0)` 或等自动复位回默认脸，**别连续触发导致状态叠加**。可用表情名是 exp3 参数 ID（`ParamNN`，如 Param71），数量 = exp3 文件数；对比截图让 read-image 念出 off/on 差异（眼睛/眉毛/嘴巴/情绪）。
4. **表情是瞬时表达（默认 3 秒自动复位），动作是刻意行为**（U-NO 语义，2026-08-08 用户要求「表情触发后 3S 回到正常」）：expression-store 的 `applyValue` 用 `DEFAULT_AUTO_RESET_SECONDS = 3`——调用方未传 duration 时 3 秒复位回默认脸（对齐 VTS 真人直播「热键切表情 → 回默认脸」）；显式传 0/负数 = 永久保持（持续脸红等场景）。AI 工具/UI/测试触发都走同一复位路径。

## ⚠️ 用户反馈「表情没归位/上一个表情带入」的排查（2026-08-08 实测：先做对照实验，别默认是复位 bug）

**症状**：用户确认表情时反馈「做完没回默认」或「做下一个表情时上一个的参数带入」。**先区分三种可能再动手**：a) 真残留（复位链路断）；b) **表情自带效果**（模型制作者把红晕/装饰设计进某个表情，触发它就出现）；c) 复位时机慢（3s 保持 + 0.5s fade-out = **3.5s 才完全归位**，用户在 2~3.5s 之间看会觉得「没归位」）。

**排查链（U-NO 实测顺序，一锤定音的是对照实验）**：
1. **CDP 参数扫描**：`useExpressionStore().$state.expressions` 全部 currentValue 是否 = modelDefault；coreModel `getParameterValueById` 全参数非零扫描。全零 = store 层干净 → 问题不在复位逻辑。
2. **⚠️ CDP 截图会骗人（本会话第二实例）**：`Page.captureScreenshot` 走合成管线，与真实窗口 `screencapture -l <winId>` 结果在色彩/细节上可能不一致——判断「画面是否归位」**必须以真实窗口截图为准**，CDP 截图显示干净不能否定用户观察（本会话：CDP 干净但真实窗口有红晕，最后证明是表情自带）。
3. **像素级定量对比（比视觉模型客观）**：视觉模型会把模型自带淡粉误读成「红晕残留」。用 PIL/numpy 对比「触发前 reset」vs「复位后」截图的脸颊区域 R-G 均值（红晕指标）：相等 = 复位干净。**必须用 hermes venv 的 python**（`/Users/fee/.hermes/hermes-agent/venv/bin/python3`）——系统 python3 是 3.9，numpy 编译给 3.11 会 `_multiarray_umath` 不匹配。
4. **「自带 vs 残留」判定（关键）**：a) 插桩 `coreModel.setParameterValueById` 记录触发某表情时**全部**写入参数（伊拉利娅 expression5 星星 = Param69 + ParamEyeLOpen/ROpen，Param69 同时驱动星瞳 + 眼下红晕）；b) **干净环境单独触发该表情**截图 vs 「前一个表情复位后触发它」截图，两者红晕一致 = 自带，不是带入。对照实验比争论快。
5. **查 cdi3 参数名确认语义**：红晕类参数（Param72 爱心/Param69 星星/Param67 生气等）在 cdi3 的名字即效果名——「星星」表情带眼下浅粉红晕是正常设计。VTS 皮套常见「表情 = 参数开关 + 自带装饰」，且**多个表情可能共享同一类视觉效果**（不同参数驱动相似外观）。
6. **复位时机感知**：触发后 3s 才开始 fade-out（500ms），3.5s 完全归位。用户若反馈「没归位」先用 clarify 三选一（时机慢 / 淡出残留 / 衔接问题）定位，再决定是缩短保持时长/加快 fade-out 还是查复位链路。

**结论规律**：VTS 皮套表情常自带装饰（红晕/光效/部件），用户说「带入」时先做「干净环境单独触发」对照实验证明是否自带——**不要默认是复位 bug**。判定「画面归位」用真实窗口截图 + 像素定量对比，不用 CDP 截图。

### 像素定量验证速查（read-image/MiMo 误判或超时时的兜底，2026-08-08 实测）

视觉模型（read_image.py → MiMo）本会话 3 次误判（红晕残留误报、生气误读微笑、星星红晕误判带入），且服务会超时（`IncompleteRead` chunked 错误）。**定量分析一锤定音**：

```bash
/Users/fee/.hermes/hermes-agent/venv/bin/python3 <<'PY'
from PIL import Image
import numpy as np
a = np.array(Image.open('x.png').convert('RGB')).astype(float)
h, w, _ = a.shape
# 睁眼/闭眼判定：眼睛区域眼白占比（睁眼 ~25%，闭眼 ~0%）
eye = a[int(h*0.25):int(h*0.40), int(w*0.35):int(w*0.65)]
white = (eye.min(axis=2) > 200).mean() * 100
print(f'眼白占比={white:.1f}%')
# 红晕判定：脸颊区域 R-G（红晕 +1.4，无红晕 +0.7）
cheek = a[int(h*0.45):int(h*0.65), int(w*0.35):int(w*0.65)]
print(f'脸颊 R-G={cheek[...,0].mean()-cheek[...,1].mean():+.1f}')
PY
```

- **必须用 hermes venv python**（系统 python3 是 3.9，numpy 编译给 3.11 报 `_multiarray_umath` 不匹配）
- **⚠️ 窗口尺寸变化使像素对比失效**：screencapture 窗口被拖动/缩放后 shape 不同，直接 `np.abs(ref - after)` 报 broadcast 错——**必须同尺寸成对拍**（触发前/复位后紧邻拍），或用相对区域比例（x/y 用 `int(h*0.25)` 这类百分比）
- **眨眼 dip 陷阱**：采样眼睛参数避开眨眼 150-300ms 窗口（眼睛短暂到 0），多次采样取稳定值，别把眨眼中间帧当「卡住」

## ⚠️ 「表情/道具卡住不复位」根因：双写入源 + localStorage 残留（2026-08-08 实测）

**症状**：表情（含道具类 Param91 魔法书/101 法杖/41 帽子）触发后 3 秒自动复位**不生效**，永远停在激活状态。store `resetAll()` 后 `expressions` 全部 currentValue=0，但画面道具仍显示。

**根因链（U-NO 实测）**：
1. **两个写入源都写 coreModel 同一批参数**：
   - `expression-controller.applyExpressions`（每帧 final 插件）：管理 expression-store 已注册的参数（触发写目标值、复位 fade 回默认）
   - `Model.vue` loadModel 里的「道具参数驱动」段（遍历 `modelParameters` 额外 `Param*` 键，value>0 写 coreModel）——**重复写入源**
2. **modelParameters 是 `useLocalStorageManualReset('settings/live2d/parameters')` 持久化**：道具参数值（Param91=1 等）写入后留在 localStorage，**expression-store 的复位不清它**（resetState 只清 modelParameters 自己的 22 标准键，且没人调用）
3. 结果：loadModel 时道具段把残留的 Param91=1 硬写 coreModel；expression-store currentValue=0 → applyExpressions 认为 noop 跳过 → **残留永远不被清 = 卡住**

**判定**：CDP 读 coreModel `getParameterValueById('Param91')`=1 但 store `expressions.get('Param91').currentValue`=0 → 双写入源实锤。再查 `localStorage['settings/live2d/parameters']` 是否含 Param91=1（持久化残留）。

**修复模板（Model.vue 道具驱动段）**：道具驱动段**跳过 expression-store 已注册的 parameterId**（这些由 expression-controller 统一管理，含复位）；只驱动未被表达式系统注册的额外参数：
```ts
const expressionStore = useExpressionStore()
const expressionManagedParamIds = new Set(
  Array.from(expressionStore.expressions.values()).map(e => e.parameterId),
)
for (const [key, value] of Object.entries(modelParameters.value)) {
  if (STANDARD_PARAM_KEYS.has(key) || !/^Param/i.test(key) || !(value > 0))
    continue
  if (expressionManagedParamIds.has(key))
    continue
  coreModel.setParameterValueById(key, value)
}
```
**同时清理 localStorage 残留**（一次性）：`delete obj.Param91` 等键后写回——否则 reload 后残留值重新进入 modelParameters。

**验证链**：CDP 清残留 → reload → coreModel Param41/91/101 归零 → 触发 expression15 → fadeIn 0→1（约 500ms）→ 保持 → 自动复位 fadeOut 1→0（约 200ms）→ **道具消失**。typecheck/eslint/vitest 全绿。

**⚠️ 教训**：同一批 Live2D 参数只能有一个「每帧写入方」。expression-store 已注册的参数（VTS 皮套的 ParamNN 都是，因 vtube 合并后全进 expressions）**绝不能再从 modelParameters/localStorage 直接驱动**——那是另一份状态，复位链路断。判断标准：参数在 expression-store 注册表里 → 交给 expression-controller；不在 → 才走 modelParameters 直驱。

## 用户北极星：AI 模拟 VTS 驱动皮套（2026-08-08 用户明示，最高优先级）

用户对 U-NO 的最主要诉求：**让 AI 像 VTS 真人主播那样完整驱动皮套**（表情/动作/道具/参数），**重点是驱动逻辑**——引擎怎么把 AI 意图变成皮套动作；**皮套文件（.moc3/.exp3/.model3.json 等）零修改**；驱动引擎调好后，交付「皮套嵌入标准」（什么样的皮套拿来就能被驱动）。任何 U-NO 驱动类任务先对齐这个目标：改驱动逻辑 ≠ 改皮套；交付物要包含嵌入标准。

### 三层对比结论（VTS 黄金标准 vs U-NO 现状 vs 开源项目，2026-08-08 调研）

**U-NO 驱动引擎已是所有对比对象里最完整的，核心无需大改**：

| 维度 | VTS 标准 | U-NO 现状 | 开源最佳（Persona Engine 等） |
|---|---|---|---|
| 参数注入 | set/add/multiply + weight | ✅ 8 级优先级仲裁器（更强） | ❌ 无仲裁 |
| 表情 fade | fadeTime 0~2s，fade-out 复用 fade-in | ✅ 独立 fadeIn/fadeOut 500ms | ❌ 直接切换 |
| 保活 | ≥1 次/秒重发否则回落 | ✅ 渲染循环 60FPS 持续驱动 | ❌ |
| 表情复位 | 主播手按 | ✅ 3s 自动复位（解决 AI 卡表情） | ❌ |
| 情绪→表情 | 手按热键 | ✅ 语义桥（关键词+人工覆盖持久化） | model_dict.json 静态映射 |
| 动作 | TriggerAnimation | ✅ 候选链回退 + degraded | ❌ |
| 连续参数 | 面捕+注入 | ✅ gaze + 生命感插件 | ❌ |

**开源项目三种情感驱动范式**：① Prompt 标签协议（Open-LLM-VTuber `[happy]`、Persona Engine `[EMOTION:happy]`——标签嵌入 LLM 输出文本解析）；② Embedding 向量匹配（GPT-vup——回复文本向量 vs 预定义动作向量余弦相似度）；③ 纯音频驱动（AI-Waifu-Vtuber——仅 VTS 口型）。**U-NO 的 ACT token 属于①的变体且更结构化（JSON payload 而非文本标签）**。Persona Engine 唯一优势：字符偏移 → TTS token 时间戳 → 同句内精确切表情（低优先级增强）。

**已识别差距（都不是必须）**：① 同句内表情随语音时序变化（Persona Engine 独有，需 TTS token 级时间戳，低优先级）；② 表情衔接互斥 + watchdog 防卡（用户已提，渐变已落地，互斥/watchdog 待实施——下一个最有价值项）；③ ArtMesh 染色/场景道具/物理覆盖（VTS 有、U-NO 无，低优先级）。

调研报告位置：VTS 拆解 → `references/vts-driving-logic-analysis.md`；开源项目对比 → `~/Desktop/AI-VTuber-驱动链路对比报告.md`；综合对比+嵌入标准 → `~/Desktop/U-NO-驱动对比报告.md`。

### 皮套嵌入标准（用户交付物，皮套文件零修改）

**核心原则**：U-NO 通过 vtube.json 桥接 + OPFS 中间件自动补齐注册，皮套拿来即用。

- **必需**：Cubism 2/3/4/5（.moc3+.model3.json+纹理）；model3.json 引用有效；exp3 表情文件在包内（推荐在 `FileReferences.Expressions` 声明，VTS 导出常缺——U-NO 从 vtube.json Hotkeys 自动补齐）；VTS 皮套带 `*.vtube.json`（自动补全表情/动作注册表）；自定义参数建议 `ParamNN` 命名。
- **推荐**：道具做模型内 ArtMesh+参数控制（如 Param91 魔法书，AI 可驱动显隐；独立场景 Item 道具 U-NO 暂不支持）；表情单参数 exp3（VTS 惯例，fade 渐变让单参数也有动画感）；motion3.json 带 FadeInTime/FadeOutTime；cdi3.json 参数中文名（AI 提示词显示「惊讶/生气」而非 Param71）。
- **排除项**：moc3 版本 >6（Cubism 6 导出，引擎只支持到 5.x）；多子模型同 zip（basename 冲突拆包）；MOC >100MB（阻断阈值，30MB 只是 warning）。

## ⚠️ 「眼睛卡在闭合/半闭不复位」根因（最终版）：双 blink 系统基线污染（2026-08-08 实测，本会话两轮排查）

**症状**：眼睛长时间停留在半闭/闭合（ParamEyeLOpen≈0.3 静止数秒，非眨眼），真实窗口截图「眼睑下垂、疲惫」，CDP 截图可能显示正常（合成管线骗人）。用户表述：「眼睛又自己闭上了」「回归不了默认值」。

**根因链（U-NO 实测，两轮排查最终确认）**：
1. **U-NO 在 expression 启用时 null 掉引擎原生 eyeBlink**（Model.vue `internalModel.eyeBlink = null`，注释：SDK eyeBlink 在 motionUpdated=false 帧运行会与表情 final 插件值冲突）——合理决策
2. **但 U-NO 自己注册了两个 blink 系统，都挂在 final 阶段**：
   - auto-blink：`useMotionUpdatePluginAutoEyeBlink`（motion-manager.ts，Model.vue:435 注册）——恢复基线 = `modelParameters.leftEyeOpen`（=1，正确）
   - life blink：`createBlinkPlugin`（plugins/blink.ts，Model.vue:441 经 `registerAllLifePlugins` 注册，后注册后执行）——`preBlinkLeft = baseLeft`（**读 coreModel 当前值**）
3. **污染机制**：life blink 最后执行；它若在 auto-blink 眨眼 dip 中途读取当前值（如 0.3），就把 0.3 固化为恢复基线 → 之后每次眨眼都恢复 0.3 而非 1 → **眼睛永远半闭**（自锁循环：读 0.3 → 恢复 0.3 → 下次又读 0.3）
4. widen 脉冲是次要问题：surprised 情绪时 `widenLeft = baseLeft` 也读当前值，同样被污染

**判定（决定性实验，比插桩快）**：`localStorage.setItem('life-plugin:blink', 'false')` → reload → 采样 ParamEyeLOpen：**8s 稳定在 1、仅 1 次正常眨眼 dip = 实锤双 blink 冲突**（life blink 是元凶）。插桩佐证：`setParameterValueById` 调用栈全部指向 `blink.ts:117/129`（life blink），auto-blink 完全没写——因为 life blink 后注册后写覆盖。

**修复模板（blink.ts，已 249 tests 通过）**：
```ts
// 恢复基线用 modelParameters 用户设置（leftEyeOpen=1），不用 coreModel 当前值
blinkState.preBlinkLeft = clamp01(ctx.modelParameters.value.leftEyeOpen)
blinkState.preBlinkRight = clamp01(ctx.modelParameters.value.rightEyeOpen)
// widen 恢复值同样用 modelParameters
blinkState.widenLeft = clamp01(ctx.modelParameters.value.leftEyeOpen)
// 闭眼检测仍用当前值（baseLeft ≤ closedEyeThreshold 时跳过 blink dip / widen 脉冲）
```
- **要点**：恢复目标 = 「用户期望值」（modelParameters），检测用「实际值」（coreModel）——两套读数职责分开。不要用 `Math.max(baseLeft, 1)`（会破坏半闭惊讶轻瞪语义，测试期望 0.6×1.3=0.78）
- **次要修复**：表情闭眼（base ≤ threshold）时跳过 widen 脉冲（0×1.3=0 干扰表情），只 schedule 保持 surprised 2× 速率

**验证链**：vitest blink.test.ts 7 用例（+1 表情闭眼跳 widen）+ 全量 249 passed + typecheck/eslint 0；运行时 10s 采样：3 次正常眨眼（dip ~0.01、250-300ms 恢复）、**91.9% 时间 ParamEyeLOpen=1**（修复前：静止 0.309 数秒 + 最长静止 4s+）。

**⚠️ CDP 采样 vs 真实窗口差异教训**：眼睛参数采样必须避开眨眼 dip 时机（眨眼 150-300ms 眼睛会短暂到 0）——多次采样取稳定值，别把眨眼中间帧当「卡住」。定量判定睁眼/闭眼：眼睛区域眼白占比（睁眼 ~25%，闭眼 ~0%）见上文像素验证速查。

**⚠️ 架构教训**：**同一参数只允许一个「final 阶段」写入方**。双 blink（auto-blink + life blink）、双写入源（expression-controller + Model.vue 道具段）都是同构 bug——后注册的读前者的中间值做基线，自锁。排查任何「参数回不到默认」先列全所有 final 阶段写入方 + 注册顺序（后注册者覆盖前者）。

**📤 把 U-NO 改动推 GitHub**（提交/PR/皮套不入库验证/双 checkout 核对/pre-commit 钩子 SKIP 绕过）→ `references/uno-github-sync-workflow.md`
**📦 U-NO 发布新版本**（squash 合并 → 打 tag → build:mac → gh release create/upload → ad-hoc 签名说明）→ `references/uno-release-workflow.md`

## 表情"触发成功但画面不变"排查清单（2026-08-08 实测，按顺序查）

表情驱动链路：`store.set(name,1)` → store 值变化 → 渲染循环 `applyExpressions` 写 coreModel → 模型变形。**store 层成功 ≠ 画面有变化**，逐层查：

**⚠️ 生命感插件调试开关（2026-08-08 实测，隔离元凶最快手段）**：每个 life 插件（blink/breathing/gaze/head-sway）可独立开关：`localStorage.setItem('life-plugin:<name>', 'false')` → **reload 生效**（注册在模型加载时评估）。用「逐个禁用 → reload → 观察」二分定位哪个插件污染参数（本会话靠禁 blink 实锤双 blink 冲突：禁后眼睛 8s 稳定 1）。开关逻辑在 `composables/live2d/plugins/index.ts` 的 `lifePluginEnabled()`；查当前值 `localStorage.getItem('life-plugin:blink')`。

## ⚠️ VTS 式表情渐变（fade）——「触发只增加素材/表情一帧跳变、没有动画感」的修复（2026-08-08 实测）

**症状**：用户说「表情只是增加了一个素材、动画没用上」——触发后对应 ArtMesh 部件瞬间出现/消失，无过渡。VTS 里表情热键是 exp3 通过引擎 ExpressionManager 播放，带 **FadeInTime/FadeOutTime 渐变**（CubismExpressionMotion 的 fadeWeight 插值），U-NO 的"表情动画感"全在 fade 上。

**根因链（U-NO 实测）**：exp3 文件本身**没有关键帧**，只有 `Parameters: [{Id, Value, Blend}]` 终值定义（VTS 惯例：每表情热键=单参数）。动画感完全来自 fade。但 U-NO 因时序冲突禁用了引擎原生 expressionManager（Model.vue `motionManager.expressionManager = null`，注释「SDK manager 在 motionManager.update 后运行会覆盖 final-plugin 值」），自研 expression-controller 的 `applyExpressions` 每帧直接 `setParameterValueById(blendedValue)` **硬写终值** → 0→1 一帧跳变。

**修复模板（expression-controller.ts，最小外科手术）**：
1. `applyExpressions(coreModel, now)` 加时间参数；目标值变化时经 `fadeTo()` 插值：记录 `{from, to, startAt, duration, value}` 到 `fadeStates` Map，未完成前返回 easeOutCubic 插值，完成直写目标并清状态。`store.currentValue` 仍是语义目标（LLM 工具读它不受影响），fade 只在渲染层。
2. exp3 的 `FadeInTime/FadeOutTime`（秒）解析进 `fadeDurations`（参数级），未声明回退 `DEFAULT_FADE_DURATION_MS = 500`。
3. **active→inactive 复位也要 fade**：reset 循环遍历 `activeLastFrame ∪ fadeStates`（否则第一帧后被清空、渐出中断），fade-out 用 fadeOut 时长。
4. **⚠️ 单位陷阱（实测咬人）**：引擎 `InternalModel.update(dt, now)` 里 `now /= 1e3` → **motionManager.update 收到的 ctx.now 是秒**；fade 的 duration 用毫秒 → 调用处必须 `controller.applyExpressions(ctx.model, ctx.now * 1000)`。否则 `elapsed/duration ≈ 0.016/500` 渐变停滞（表现为参数每帧 +0.0001 缓慢爬升、永远到不了目标值——采样轨迹一眼识别）。
5. `dispose()` 清 fadeStates/fadeDurations/activeLastFrame。

**验证链**：vitest 新增 2 用例（fade in 多帧逼近非跳变 + fade out 回 blend 恒等值）→ 248 passed → CDP 采样 coreModel 参数轨迹（`getParameterValueById('Param67')` 每 120ms）：渐入 0→1（约 500ms easeOutCubic：0.49@121ms/0.85@243ms/0.97@363ms/1.0@485ms）→ 保持 2.5s → 自动复位渐出（1→0.9→0.39→0.1→0，约 500ms）→ 连拍截图视觉确认生气表情分阶段出现（眼睛睁开→眉毛聚拢→嘴型变化→成型）。

**⚠️ 测试环境提示**：fade 单测的 fake coreModel 的 `modelDefault` 必须设 0（贴近 VTS 皮套 ParamNN 默认 0）；若用 1 会走进 Add blend 错误路径（modelDefault+1=2）。`applyExpressions` 的默认 `now = Date.now()` 是毫秒，测试传毫秒即可。

1. **`settings/live2d/expression-enabled` 开关**（U-NO `composables/live2d/live2d.ts`）：默认 **false** 时 Model.vue 的 `initExpressionController` 不执行 → expression store 空（`modelId=''`、`expressionGroups` 空）→ 表情全不可用。已修为版本化存储默认 true（`useVersionedLocalStorageManualReset(..., true, {defaultVersion:'2.0.0'})`，旧裸值 false 自动重置）。**症状**：`store.set('__probe__',1)` 返回 `available` 为空或 `expressionGroups` 空。
2. **主窗口离屏 → Pixi Ticker 停止 → 渲染暂停**（本会话最大坑）：主窗口被隐藏（用户点关闭按钮 → `window.hide()`，CGWindowList `on=false`）时 `Ticker.shared.started=false`，`applyExpressions`/motion update 全部停跑 → **store 值正确（ParamNN=1、autoResetAt 已设）但模型画面纹丝不动**。排查：CDP 查 `Ticker.shared.started`（`/@fs/.../.vite/deps/@pixi_ticker.js` 的 `Ticker.shared.started`）；窗口列表 `CGWindowList` 看主窗口 `on` 字段。恢复：显示主窗口（托盘单击 `toggleWindowShow`）后渲染恢复。**注意两种隐藏场景**：① 用户点关闭按钮（`close`→`window.hide()`，窗口对象还在）；② **macOS 透明 panel 窗口启动后 ready-to-show 永不触发 → 从未 show**（CGWindowList 根本看不到窗口、`screencapture -l` 失败；AppleScript `System Events` 却能看到 "U-NO" 窗口对象 = 交叉验证法；electron-vite 改 main 不热重启需手动 kill）。**Pixi8 Application 默认独立 ticker（sharedTicker:false）**——`Ticker.shared.started=false` 可能只是 shared 空转，不代表 app 渲染循环死了；`shared.start()` 后满速也不能反推 app 在渲染，以用户实际窗口画面是否变化为 ground truth。
3. **CDP `Page.captureScreenshot` 会骗人**：走合成管线强制渲染帧，**离屏窗口的截图可能显示"有表情"而用户实际窗口没变**——视觉验收必须对照用户实际窗口（read-image 分析 + 用户确认），不能只看 CDP 截图。
4. **OPFS 缓存未合并 vtube**：`FileLoader.createSettings` 的 vtube patch 因 Vite 模块实例分裂（预打包副本 vs 源码副本）不生效 → 需在 **OPFS `save` 时把 vtube 合并写入缓存的 model3.json**（只做 cache-miss 展开时合并不够，cache-hit 读到的是未合并旧缓存）→ **bump `live2DOpfsCacheVersion`**（v3→v5）让旧缓存失效重建。验证：读 OPFS 缓存里的 model3.json `FileReferences.Expressions` 条数。
5. **表情「触发成功但画面只是素材/部件硬切、没有动画感」——驱动层缺渐变插值（2026-08-08 用户纠正「只是增加了一个素材，表情动画没用用到」后取证）**：store 值正确、参数也写进 coreModel（画面确实变了），但**效果是 0→1 一帧跳变**（VTS 里一个表情热键播放的是整个 exp3 动画：多参数联动 + 淡入淡出关键帧）。判定与修法：
   - **判定**：先读 cdi3.json 参数名确认该 ParamNN 是「表情参数」还是「道具/素材开关」（伊拉利娅：Param71=惊讶 / Param67=生气 / Param41=帽子 / Param91=魔法书 / Param101=法杖——VTS 皮套的「表情」很多是**素材开关参数**，一个 exp3 = 一个 Param 置 1）；再读驱动层每帧应用函数（expression-controller.ts 的 `applyExpressions`）确认是 `setParameterValueById` 直写终值还是带时间插值。
   - **根因模板**：自研 controller 每帧 `coreModel.setParameterValueById(paramId, modelDefault + currentValue)` 直写终值，`applyValue` 把 currentValue 从 0 直接跳 1 → 无过渡。**修复方向是给每帧应用加时间插值渐变（如 300-500ms 从旧值 lerp 到新值，等价 VTS fadeTime），不是恢复引擎原生 expressionManager**——Model.vue:551 主动 null 掉它是因为「SDK manager 在 motionManager.update() 后运行、每帧覆盖 final-plugin 值」（时序冲突），恢复会让表情与 blink/motion 插件打架。**U-NO 用自研 controller 替代引擎 manager，但丢了淡入淡出——补渐变在自研层做，别碰引擎**。
   - **引擎 update 时序**（判断能否复用引擎 manager 的关键）：`updateMotions → saveParameters → expressionManager.update → eyeBlink → physics/pose → model.update → loadParameters`——引擎表情更新在动作后、眨眼前；自定义插件若在引擎 update 之后写参数会被 expressionManager 覆盖。
   - **验证链**：触发表情后 2s 内连拍 2-3 张截图应看到**渐变中间帧**（而非两态跳变）；对比 reset/on 截图差异读眼睛/眉毛/嘴（用户 ground truth 优先，见 §排查清单 3）。

## VTS 皮套「部件级旋转」参数体系：无 Editor 做动作的钥匙（2026-08-08 实测）

cdi3.json 里除了道具/表情开关，还有一批 `Param_Angle_Rotation_N_ArtMeshXXX` 参数（GroupId=ParamGroupN，每个 ArtMesh 5-7 个，N=1..7）——**VTS 导出时给每个 ArtMesh 部件自动生成的旋转控制通道**。这是不用 Cubism Editor 也能让部件动（挥手/点头/摇头）的钥匙：

- **定位**：cdi3.json `Parameters[].Id` 匹配 `/^Param_Angle_Rotation_\d+_ArtMesh/`；moc3 里部件名以 `ArtMeshXXX_Skinning` **ASCII** 形式存在（`strings` 可读；UTF-8/UTF-16 中文名扫不到——部件名就是 ASCII 编号，别浪费时间找中文）
- **运行时有效**：待机动画 Scene1.motion3.json 的 Curves 就在驱动这些参数（`Param_Angle_Rotation_1_ArtMesh488`=45°、`_2`=-45°、`_4_ArtMesh452` -22.3→-45 摆动）——注入即生效，与 Editor 制作的动作在引擎眼里无差别
- **语义缺口**：cdi3 只给参数名、不给「参数↔身体部位」映射。定位手臂/头/腿两种方案：
  - **A. 运行时探测（推荐）**：U-NO 加载模型 → 逐个注入 `Param_Angle_Rotation_1_ArtMeshXXX=45°` → 截图对比哪个部件动（同找 Param91=魔法书 的方法，10-20 分钟精确）
  - **B. 几何推断**：解析 moc3 ArtMesh 顶点包围盒按位置猜（左右侧/上部/独立=手臂），有歧义需合并相邻部件
- **参数总数校验**：moc3 参数数（parse_moc3.py 读）== cdi3 参数数 → 无隐藏参数；不等 → moc3 里有未暴露参数

## 无 Editor 制作动作（手写 motion3.json）

motion3.json 是纯 JSON 时间轴（Curves + Segments），可**直接手写/脚本生成**，Editor 只是可视化工具。挥手 = 让旋转参数来回摆动：

```json
{ "Version": 3,
  "Meta": { "Duration": 2.4, "Fps": 30, "Loop": false, "CurveCount": 1, "TotalSegmentCount": 2, "TotalPointCount": 4, "UserDataCount": 0, "TotalUserDataSize": 0 },
  "Curves": [ { "Target": "Parameter", "Id": "Param_Angle_Rotation_1_ArtMeshXXX",
    "Segments": [0, 0,  0.4, 45,  0.8, -45,  1.2, 45,  1.6, -45,  2.0, 45,  2.4, 0] } ] }
```

Segments 线性段 = `[t0,v0, t1,v1, ...]`；带缓动的贝塞尔段以 `1` 开头 + 控制点（参照 Scene1.motion3.json 实例）。生成后注册进 model3.json Motions（或 vtube 桥）→ `playMotion({group})` / LLM 工具直接可播。

## VTS 皮套文件完整性审计清单（只读，2026-08-08 实测）

查「皮套文件是否完整」按此顺序（全部只读，不做任何修改）：

1. **model3.json FileReferences**：Moc/Textures/Physics/DisplayInfo/Motions/Expressions 全部路径 stat 存在性
2. **vtube.json 引用**：FileReferences.Icon/IdleAnimation/IdleAnimationWhenTrackingLost + Hotkeys[].File —— VTS 导出的动作/表情注册在 vtube.json（model3.json 常空），审计必须过这层桥
3. **zip 完整性**：`unzip -t`（No errors detected 即完整）
4. **exp3 内容抽查**：`Type: "Live2D Expression"` + Parameters[] 合法（VTS 惯例单参数 `ParamNN=1 Add`）
5. **moc3 头部**：magic `MOC3` + uint32 LE version（3=Cubism4.0 / 4=4.2 / 5=5.0 / 6=5.3）；`~/Desktop/codex项目列表/皮套资源/tools/parse_moc3.py` 读参数总数/范围/ArtMesh 数/顶点数
6. **cdi3 参数名**：确认道具/表情参数存在；GroupId 分布（ParamGroupN = 旋转组，无 Group = 道具/表情开关）
7. **语义确认「非缺失」**：多出的 PNG = vtube.json `FileReferences.Icon`（模型图标）；`*.cfg` = Live2DViewerEX 配置；`items_pinned_to_model.json` Items 空 = 无场景道具（扫把/书都在模型内 ArtMesh，正常）
8. **动作热键分布**：vtube Hotkeys Action 计数（ToggleExpression/TriggerAnimation/RemoveAllExpressions）——**0 个 TriggerAnimation 不是 bug**：皮套本身就只有待机动作，`availableMotions` 只有 `["Idle"]` 是正常现象，不是 vtube 桥漏接

伊拉利娅皮套实测数据（4 版本全完整、373 参数/748 ArtMesh 明细）→ `references/iralia-audit-and-motion-crafting.md`

## VTS 导出模型的注册表：vtube.json（model3.json 常空）

VTS 导出的皮套 **model3.json 的 `FileReferences.Motions/Expressions` 经常为空**——动作/表情注册在 `*.vtube.json`（同目录）。任何读取动作清单的运行时（U-NO、自研工具）都要过这层桥：

| vtube.json 字段 | 注入目标 | 坑 |
|---|---|---|
| `FileReferences.IdleAnimation` | `Motions.Idle` | 只处理它时漏掉 TrackingLost |
| `FileReferences.IdleAnimationWhenTrackingLost` | `Motions.Idle`（追加，同组轮播） | **常被漏**——失焦待机动画丢失 |
| `Hotkeys[]` `Action: "ToggleExpression"` + `File: *.exp3.json` | `Expressions` | 按 File 去重 |
| `Hotkeys[]` `Action: "TriggerAnimation"` + `File: *.motion3.json` | `Motions.<热键Name>` | **很多 loader 只处理 exp3，动作热键全丢 → 动作清单只剩 Idle** |
| `Hotkeys[]` `Action: "RemoveAllExpressions"` | 过滤 | Name/File 均空 |

- 校验：model3.json 的 Motions 组数 vs 目录实际 `*.motion3.json` 数；差距大 = vtube 桥没接全。
- U-NO 参考实现：`packages/stage-ui-live2d/src/utils/live2d-zip-loader.ts` 的 `mergeVtubeJsonIntoSettingsJson`（ensureMotions/pushMotion 辅助、按 File 去重、vtubeRefRelativeToSettings 跨目录换算）。
- 症状链（AI 无法驱动动作时）：vtube 桥缺 TriggerAnimation → `availableMotions=["Idle"]` → systemPrompt 注入的动作清单空 → LLM 不知道可用动作 → 只说"没有模型加载/只能文字描述"。**查 localStorage `settings/live2d/available-motions` 立刻定性**。
- ⚠️ "每组只有一个参数"不是 bug：VTS 惯例是每个表情热键对应一个独立的单参数 exp3.json 文件（如 `exp3.json` 内只有 `[{Id:"Param71", Value:1, Blend:"Add"}]`）。U-NO 的 expression-controller.ts 正确遍历了 exp3 的全部 Parameters[]，数据层没有压缩。对比：引擎原生的 multi-parameter expression（如 Cubism Editor 制作的）才会在单个 exp3 中定义 5-10 个参数联动。

## VTS 皮套的「道具/贴图」：真实形态 + 审计 + 参数驱动（2026-08-08 实测）

用户问「皮套的扫把/魔法书道具怎么用上、冗余文件是什么」时——**别假设道具是独立文件**。VTS 场景道具分三种形态，先分清再动手：

| 形态 | 在哪 | 怎么用 |
|---|---|---|
| **① 模型内 ArtMesh 道具（最常见）** | **不是独立文件**！扫把/魔法书/法杖/帽子是模型自带的 ArtMesh 部件，由 **cdi3.json 的 `Parameters`** 暴露控制参数（如伊拉利娅：`Param91 魔法书` / `Param101 法杖` / `Param41 帽子` / `Param95-99 书页`=翻页） | 用「道具参数驱动」（下文）写参数值即显示/动画 |
| **② VTS 场景道具（Items）** | `items_pinned_to_model.json` 的 `Items: []` 数组 + 独立 PNG（放 `ItemSettings` 引用） | 本会话实测伊拉利娅 **Items 为空**——无场景道具，扫把/书全在模型内 |
| **③ 模型图标/封面** | vtube.json `FileReferences.Icon: "*.png"`（如 332KB 的 c2a634b8...png） | **VTS 模型列表缩略图，不是冗余**！U-NO 用自定义 UI 不显示它，但文件必须留着（别当垃圾清理） |

**审计结论规律**：VTS 皮套「包里多出来的 PNG」→ 先查 vtube.json `FileReferences.Icon`（模型图标）和 `ItemSettings`（场景道具）；「道具去哪了」→ 查 cdi3.json `Parameters` 里名字含 扫把/书/杖/帽/剑 等的参数（`/扫把|魔法书|法杖|帽子|书页|扫帚|魔杖/i` 过滤）。`cc-*.cfg`（如 `set_idle_anim'白猫大魔女'`）= Live2DViewerEX 配置，U-NO 不用。cdi3.json 的 Parameter 对象只有 `{Id, GroupId, Name}`（**范围在 moc3 二进制里，cdi3 读不到 min/max**）。

### 道具参数驱动：modelParameters store 只写硬编码 22 个标准参数（坑）

U-NO 的 `Model.vue` 每帧应用参数**只写 22 个标准键**（`ParamAngleX/EyeLOpen/MouthOpen...`，对应 `modelParameters.value.angleX/leftEyeOpen/...`）——**额外键（Param91/101/41 等）存进 localStorage 但从不写入 coreModel → 道具纹丝不动**。判定：`store.set('Param91', 1)` 后 localStorage 有值、但角色道具无变化 + CDP 截图道具不出现。

**修复模板**（已 typecheck/eslint/246 tests 通过 + 视觉验证：Param91/101/41=1 → 角色右手持发光法杖 + 左手悬浮魔法书）：

```ts
// 标准 22 键白名单（angleX, angleY, ..., breath）——每个键一行，antfu/consistent-list-newline 强制
const STANDARD_PARAM_KEYS = new Set([ /* 22 个标准键名，见 Model.vue 硬编码段 */ ])
// 额外参数：Param* 前缀 + 值 > 0 才写（避免每帧用默认值覆盖模型初始道具状态）
for (const [key, value] of Object.entries(modelParameters.value)) {
  if (STANDARD_PARAM_KEYS.has(key) || !/^Param/i.test(key) || !(value > 0))
    continue
  coreModel.setParameterValueById(key, value)
}
```

**要点**：`value > 0` 守卫是关键——不写 0 值，让模型保持自身默认道具状态；`/^Param/i` 过滤避免把 view 控制键（position/scale 类）误写。eslint `antfu/consistent-list-newline` 要求数组每项一行（行内紧凑数组直接报错）。

## 引擎原生表情播放 API（untitled-pixi-live2d-engine，2026-08-08 调研）

引擎 **原生支持完整 exp3 表情动画播放**：多参数联动 + 正弦缓动淡入淡出 + Add/Multiply/Overwrite 混合。**U-NO 的 Model.vue 主动 null 掉了 expressionManager**（第 551 行），用自己的 expression-controller.ts 替代（无淡入淡出、瞬时写入）。

- **高层 API**：`model.expression(id?)` — 无参=随机，传名称/索引=指定表情
- **核心 API**：`model.internalModel.motionManager.expressionManager.setExpression(name_or_index)` — 异步加载 exp3 + 自动淡入
- **每帧自动驱动**：`InternalModel.update()` 内置 `expressionManager.update(model, now)` — 不需要额外挂 update
- **与自定义插件兼容**：blink/gaze/breathing 用 `addParameterValueById`，天然兼容表情系统的 Add 模式

完整 API 清单、exp3 格式、源码行号 → `references/untitled-engine-expression-api.md`

### 引擎原生 vs U-NO 自定义表情系统对比

| 特性 | 引擎原生 (CubismExpressionManager) | U-NO 自定义 (expression-controller) |
|---|---|---|
| FadeInTime 渐入 | ✅ ACubismMotion.fadeWeight 正弦缓动 | ❌ 瞬间写入 |
| FadeOutTime 渐出 | ✅ 自动渐出 | ❌ 3秒 setTimeout 复位 |
| 多表情叠加 | ✅ queueManager 支持多 motion 并存 | ❌ 后写的覆盖先写的 |
| 每帧 blend 计算 | ✅ calculateExpressionParameters 含权重混合 | ✅ computeTargetValue 有 blend 但无 fade weight |
| 表达式切换过渡 | ✅ 旧表情自动 FadeOut + 新表情 FadeIn | ❌ 旧值 setTimeout 归零 |

U-NO expression-controller 内部架构、hookUpdate 插件管线、桥接缺口分析 → `references/uno-expression-controller-architecture.md`

## untitled-pixi-live2d-engine 兼容性速查（U-NO 用，2026-08 实测）

- **只支持 Cubism 2/3/4/5**（README 声明；上游 issue #11 官方验证）——配 Cubism Core 6.0.1 角色主体不渲染（只剩局部部件）。Core 版本由 `DownloadLive2DSDK` 的 SDK zip 决定（5-r.5 zip 自带 Core 6.0.1；**5-r.4 zip 是 Core 5.x**）。
- **moc3 版本读取**：文件头 `MOC3` magic（4B）+ uint32 LE 版本（offset 4-8）：3=Cubism 4.0、4=4.2、5=5.0、6=5.3。zip 里直接 `struct.unpack('<I', data[4:8])`。
- **XHR 加载 blob: URL 永久挂起**（Chromium）：引擎把 zip 解压成 blob: URL 后用 XMLHttpRequest 加载 model3.json/moc3/纹理 → onload/onerror 不触发。修复：全局 patch `XMLHttpRequest.prototype.open` 对 blob: 走 fetch 桥接（详见 electron-app-testing §9）。
- **跨模块 `instanceof ModelSettings` 失败**（Vite 预打包 vs 源码副本）：settings 对象没被识别为 ModelSettings → 引擎退回字符串 URL 路径。预览路径应传 `{url, id}` 走 OPFS 中间件，不要手动构造 settings 直接传。
- **模型审计阈值**：MOC >30MB = WARNING（可导入，HEAVY RESOURCE）；>100MB = ERROR（阻止）。zip 大小 ≠ MOC 大小（纹理是大头，如 391MB zip 解压 453MB、MOC 仅 31MB）。多子模型同 zip 的 **BASENAME COLLISION** 是导入 INVALID 的常见真因——拆成单模型包即可。
