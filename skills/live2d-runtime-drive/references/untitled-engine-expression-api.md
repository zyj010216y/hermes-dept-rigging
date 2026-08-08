# untitled-pixi-live2d-engine 原生表情播放 API

> 调研日期：2026-08-08 | 引擎版本：1.3.5 | 文件：node_modules/.vite/deps/untitled-pixi-live2d-engine_cubism.js

## 核心结论

引擎 **原生完整支持** exp3 表情动画播放（多参数联动 + 淡入淡出 + 三种混合模式）。
U-NO 的 `expression-controller.ts` 是自行实现的简化版（无淡入淡出、瞬时写入），并且在 Model.vue 中主动 null 掉了引擎的 expressionManager。

## API 清单

### 高层入口（Live2DModel 上）

```typescript
// 快捷方法 —— 按名称或索引触发表情
model.expression(id?: number | string): Promise<boolean>
// 无参 = 随机表情；传索引或名称 = 指定表情
// 内部委托：model.internalModel.motionManager.expressionManager.setExpression(id)
```

### ExpressionManager（基类，Cubism 2）

| 方法 | 签名 | 说明 |
|------|------|------|
| `setExpression` | `(index: number \| string) => Promise<boolean>` | 核心方法。按索引或名称加载并播放表情（含异步加载）。string 按 `definitions[i].Name === name` 查找 |
| `setRandomExpression` | `() => Promise<boolean>` | 播放随机表情（排除当前） |
| `resetExpression` | `() => void` | 重置到 defaultExpression（空白表情） |
| `restoreExpression` | `() => void` | 恢复到 currentExpression |
| `update` | `(model: CubismModel, now: number) => boolean` | 每帧更新（含淡入淡出插值） |
| `stopAllExpressions` | `() => void` | 停止所有表情 |
| `isFinished` | `() => boolean` | 当前表情动画是否结束 |
| `loadExpression` | `(index: number) => Promise<Expression \| undefined>` | 异步加载表情文件 |

### CubismExpressionManager（Cubism 3/4/5，继承 ExpressionManager）

额外属性：
- `expressionDataType = "arraybuffer"` — 以 ArrayBuffer 加载 exp3
- `queueManager: CubismMotionQueueManager` — 表情队列管理
- `definitions` — 从 `settings.expressions` 过滤而来

### Motion 播放时附带表情

```typescript
// startMotion 的 options.expression
motionManager.startMotion(group, index, priority, {
  expression: 'happy',        // 播放动作期间附带的表情
  resetExpression: true,       // 动作结束后重置表情（默认 true）
})

// speak 的 options.expression
motionManager.speak(sound, {
  expression: 'happy',
  resetExpression: true,       // 播音结束后重置表情（默认 true）
})
```

## exp3 文件格式

```json
{
  "Type": "Expression",
  "FadeInTime": 0.5,
  "FadeOutTime": 0.5,
  "Parameters": [
    { "Id": "ParamEyeLOpen", "Value": 0.0, "Blend": "Overwrite" },
    { "Id": "ParamMouthForm", "Value": 1.0, "Blend": "Add" }
  ]
}
```

- `FadeInTime` / `FadeOutTime`：秒，默认 1.0（`DefaultFadeTime = 1`）
- Blend 类型：`"Add"` (0) | `"Multiply"` (1) | `"Overwrite"` (2)
- 引擎解析键：`FadeInTime` / `FadeOutTime` / `Parameters` / `Id` / `Value` / `Blend`

## 每帧更新链路（引擎自动驱动）

```
CubismInternalModel.update(dt, now)
  → updateMotions(model, now)          // 动作
  → model.saveParameters()             // 保存动作后参数快照
  → expressionManager.update(model, now)  // ← 引擎内置！自动调用
  → eyeBlink / focus / physics / pose
  → model.update()                     // 最终提交
```

`expressionManager.update()` → `updateParameters()` → `CubismMotionQueueManager.doUpdateMotion()` → `CubismExpressionMotion.calculateExpressionParameters()`：
- `updateFadeWeight()` — 基于 `_fadeInSeconds` / `_fadeOutSeconds` 的正弦缓动（`CubismMath.getEasingSine`）
- 对每个参数按 blendType 计算 additive/multiply/overwrite 值
- 多表情切换：`queueManager.startMotion()` 自动停止上一个，新表情从 weight=0 淡入

## U-NO 的问题与修复路径

### 问题

Model.vue 第 551-552 行主动禁用：
```javascript
// Disable built-in Cubism expression manager — our expression-controller
// replaces it. The SDK's manager runs after motionManager.update() and
// would overwrite our final-plugin values every frame.
if (motionManager.expressionManager) {
  (motionManager as any).expressionManager = null
}
```

U-NO 的 `expression-controller.ts`：
- ✅ 正确解析 exp3 的 Parameters 和 Blend
- ✅ 正确实现 Add/Multiply/Overwrite 混合
- ❌ **无淡入淡出** — 直接 `setParameterValueById` 瞬间写入
- ❌ **无动画时间轴** — 表情是二值开关，不是连续动画

### 修复路径

1. **不再 null 掉 expressionManager**（或仅在 `live2dExpressionEnabled=false` 时禁用）
2. **用 `setExpression(name)` 替代直接参数写入** — 引擎自动处理加载、淡入淡出、混合
3. **不需要额外挂 update** — 引擎 `InternalModel.update()` 内置调用
4. **与自定义插件的兼容性**：blink/gaze/breathing 用 `addParameterValueById`，天然兼容引擎表情系统的 Add 模式

### 接入示例

```typescript
// AI 发出 "表情:开心" 指令时
const em = model.internalModel.motionManager.expressionManager
if (em) {
  await em.setExpression('开心')  // 按 model3.json Expressions[].Name
  // 引擎自动：加载 exp3 → 淡入（默认 1s）→ 保持 → 切换时淡出
}
```

表情名称映射：model3.json `FileReferences.Expressions[].Name` → `CubismExpressionManager.getExpressionIndex(name)` 按 `definitions[i].Name === name` 查找。

## 关键源码位置

| 概念 | 行号（vite 预打包副本） |
|------|------------------------|
| `ExpressionManager` 类 | 2494 |
| `setExpression()` | 2615 |
| `CubismExpressionMotion` | 6083 |
| `CubismExpressionMotion.parse()` | 6212 |
| `CubismExpressionManager` | 6650 |
| `CubismMotionManager` (含 expressionManager 属性) | 7613 |
| expressionManager 创建 | 7632 |
| InternalModel.update() 中自动调用 expressionManager.update | 9761 |
| Live2DModel.expression() 快捷方法 | 5275 |
| Blend 类型常量 | 6073-6081 |
