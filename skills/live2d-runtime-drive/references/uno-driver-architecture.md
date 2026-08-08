# U-NO (moeru-ai/airi 剪枝分支) 驱动架构借鉴点

本地路径：`~/Desktop/U-NO/`（airi 0.11.3 剪枝：Electron41 + Vue3 + Live2D Cubism6）。
核心包：`packages/stage-ui-live2d`（渲染/驱动）、`packages/model-driver-lipsync`（口型）。

## 参数层 — `packages/stage-ui-live2d/src/stores/model-parameters.ts`

- `defaultModelParameters` 标准参数集：angleX/Y/Z、leftEyeOpen/rightEyeOpen、leftEyeSmile/rightEyeSmile、
  leftEyebrowLR/Y/Angle/Form ×2、mouthOpen/mouthForm、cheek、bodyAngleX/Y/Z、breath
- `useLive2dParams` Pinia store + `useBroadcastChannel('airi-stores-stage-ui-live2d')` 跨进程同步
  （electron 主/渲染进程共享同一参数状态）
- 事件钩子：`onMotionEvent(start/finish)`、`onDegradedEvent(记录 MotionMappingDegradeRecord)`

## 驱动内核 — `composables/live2d/driver/`

- `character-driver.ts`：W1 薄接口，只面向 pixi-live2d-display 单后端（宪章不做 3D/VRM 抽象）
  - `writeParameter(id, value, source)` → 经仲裁器决定谁生效（参数域外写入被拒 + degraded）
  - `playMotion(request)` → 语义候选链（resolveMotionCandidates + fallback 组）→ 播放失败继续尝试 → 全败 skipped+degraded
  - `releaseParameter(id, source?)` / `releaseSource(source)`（如 Urgent 打断结束释放）
  - `step(dtSeconds, extraReports)`：每帧合并本帧报告 → 仲裁 → 落盘
  - 事件回流：`motion.started/finished`、`param.write/param.rejected`、`degraded`
  - `toPixiMotionPriority`：Idle→PixiMotionPriority.Idle，其余→Force
- `parameter-arbitrator.ts`：多写入方竞争仲裁（PARAMETER_FADE_IN_SECONDS / FADE_OUT_SECONDS）
- `action-fallback.ts`：DEFAULT_MOTION_FALLBACK_GROUPS + resolvePlayableAction
- 后端：`untitled-backend.ts` / `legacy-backend.ts`（feature-flag 切换）

## 语义桥 — `composables/live2d/emotion-expression-bindings.ts`

- 官方情绪 ↔ 皮套表情注册名绑定；数字参数 ID 是皮套私有（无跨皮套语义），绑定按 **model-url 作用域持久化**
- 关键词启发式映射表（cdi3 中文名 + 英文）：
  `happy→[开心,高兴,笑,微笑,happy]`、`sad→[哭,难过,伤心,sad]`、`angry→[生气,愤怒,发怒,怒,angry]`、
  `think→[思考,想,think]`、`surprised→[惊讶,惊吓,惊,surprised]`、`awkward→[尴尬,无奈,awkward]`、`question→[问号,疑问,疑惑,question]`
- 人工确认覆盖优先于启发式（`setEmotionExpressionBinding` 持久化）
- 未命中绑定的情绪 → 只切动作、跳过表情层，不报错（容错设计）
- 模块下沉原因：stage-ui 依赖 stage-ui-live2d，反向 import 会成包循环 → 绑定居于 stage-ui-live2d

## LLM 工具层 — `tools/expression-tools.ts`

- `@xsai/tool` + `zod` 定义；返回 `JSON.stringify` 快照（"Serialisable snapshot returned to the LLM"）
- 工具集：`expression_set(name, value: bool|number 0-1, duration?)`（duration=秒后自动复位）、
  `expression_get(name?)`（省略列出全部）、`expression_toggle(name, duration?)`、`expression_save_defaults`
- 前置检查 `ensureModelLoaded()`：未加载模型返回 `{success:false, error:'No Live2D model is currently loaded.'}`
- ExpressionState：name/value/default/active/autoResetAt —— 统一工具结果封装

## 生命感插件 — `composables/live2d/plugins/`

- blink.ts / breathing.ts / gaze.ts / head-sway.ts / emotion-modulation.ts
- 作用：AI 只发意图，自动生命感由插件层持续补充，皮套不像"被遥控的木偶"

## 口型 — `packages/model-driver-lipsync/src/live2d/index.ts`

- `wlipsync` 库 → RAW_KEYS `A/E/I/O/U/S` → AEIOU 映射：
  `RAW_TO_VOWEL`：A/E/I/O/U 恒等；**S（静音）→ I（小口型）** 避免闭嘴瞬间口型硬切
- `createEnvelopeFollower`：one-pole 非对称包络跟随器（attack 40ms 追峰 / release 120ms 收尾），
  口型峰值紧贴音频包络 <100ms 滞后；S 类只在 volume≈0 无声块出现，包络 ≈0 兜底口型不开

## 架构决策可抄点

1. 参数写入永远走仲裁器（多源竞争），不做直接写 —— 对应 VTS 心跳保活问题：用持续驱动循环而非一次性写
2. 给 LLM 的是语义（情绪/动作意图），不是参数 ID —— 语义桥是 AI 操控的关键抽象
3. 降级不报错（degraded 记录回流），容错优先
4. 生命周期：releaseParameter/releaseSource —— AI 高优先级意图结束后让位恢复（如 Urgent 打断）
