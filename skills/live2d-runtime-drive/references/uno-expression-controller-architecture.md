# U-NO expression-controller.ts 内部架构

> 静态分析日期：2026-08-08 | 文件：`packages/stage-ui-live2d/src/composables/live2d/expression-controller.ts`

## 初始化链路（initialise）

```
Model.vue loadModel() 完成
  → initExpressionController(internalModelRef.value)     [Model.vue:574]
    → expressionRefs = settings.expressions               [Model.vue:597]
    → readExpFile = fetch(resolveURL(filePath))           [Model.vue:607-613]
    → expressionController.initialise(expressionRefs, readExpFile)  [Model.vue:615]
```

`initialise()` 内部（expression-controller.ts:113-184）：
1. 读 cdi3.json 的 Parameters[] 建 `paramNameById` 映射（Param71 → "惊讶"）
2. 遍历每个 expRef → fetch exp3.json → 解析 `Exp3Json.Parameters[]`
3. 每个参数创建 `ExpressionEntry`（含 parameterId, blend, modelDefault, targetValue）
4. 每个 exp3 构建 `ExpressionGroupDefinition`（name, parameters[]）
5. 调 `store.registerExpressions(id, groups, entries)` 注册到 Pinia store

**关键**：一个 exp3 有 N 个参数 → group.parameters 有 N 项。VTS 皮套的 exp3 通常只有 1 个参数（VTS 惯例），所以"每组只有一个参数"是数据源本身如此，不是压缩。

## applyExpressions 每帧应用

注册为 motion-manager 的 `final` 插件（Model.vue:434）：
```typescript
motionManagerUpdate.register(useMotionUpdatePluginExpression(expressionController), 'final')
```

`applyExpressions(coreModel)` 逻辑（expression-controller.ts:205-231）：
1. 遍历 `store.expressions.values()`（扁平参数 Map，非 group）
2. `isNoopValue(entry)` 跳过：Add=0, Multiply=1, Overwrite=modelDefault
3. `computeTargetValue(entry, coreModel)` 按 blend 计算：
   - Add: `modelDefault + currentValue`
   - Multiply: `currentFrameValue * currentValue`（读当前帧值，兼容 blink 调制）
   - Overwrite: `currentValue`
4. `coreModel.setParameterValueById(parameterId, blendedValue)` 直接写
5. 活跃→不活跃过渡：显式写 `modelDefault` 重置

**缺失**：无 FadeInTime/FadeOutTime 渐变（expression-controller.ts:31-32 注释："intentionally ignored"），无多表情叠加。

## motion-manager 插件系统

`useLive2DMotionManagerUpdate()` 创建插件管线，三个阶段：

| 阶段 | 典型插件 | 执行时机 |
|------|---------|---------|
| `pre` | beatSync, idleDisable | hookedUpdate 之前 |
| （引擎） | hookedUpdate.call(motionManager, model, now) | 引擎原始 update |
| `post` | idleFocus | hookedUpdate 之后 |
| `final` | **expression**, autoEyeBlink, lipSync, lifePlugins, renderKernel | 无视 handled 状态，始终执行 |

`hookUpdate` 替换 `motionManager.update`（Model.vue:446-449）：
```typescript
motionManager.update = function (model, now) {
    return motionManagerUpdate.hookUpdate(model, now, hookedUpdate)
}
```

引擎的 `InternalModel.update()` 调 `motionManager.update()` → 被 hook 拦截 → pre → hookedUpdate(引擎原始) → post → final（含 expression 插件）。

## store.set → 引擎 expressionManager 的桥接缺口

当前 `store.set('expression1', 1)` 链路：
```
store.set → resolve(name) → group → 遍历 group.parameters
  → findEntry(param.parameterId) → applyValue(entry, 1)
    → entry.currentValue = 1  // 瞬时写入
    → setTimeout(3s) → entry.currentValue = defaultValue  // 定时复位
```

下一帧 `applyExpressions` 读 `entry.currentValue` → `setParameterValueById` → 画面变化。

**缺口**：不经过引擎 expressionManager，无 FadeIn/Out，无多表情叠加。

**桥接方案**（store.set → expressionManager.setExpression）：
```
store.set('expression1', 1)
  → 查 settings.expressions[] 中 Name='expression1' 的 index
  → motionManager.expressionManager.setExpression(index)
  → 引擎自动：加载 exp3 → FadeIn → 参数 blend → 保持
```

需要：
1. Model.vue:551-553 不再 null 掉 expressionManager
2. store.set 桥接到 setExpression（激活）/ resetExpression（复位）
3. store 的 ExpressionEntry 仍保留用于 LLM 状态查询/UI 展示

## 关键源码位置

| 文件 | 行号 | 内容 |
|------|------|------|
| expression-controller.ts | 31-32 | FadeInTime/FadeOutTime intentionally ignored |
| expression-controller.ts | 113-184 | initialise() 完整解析链 |
| expression-controller.ts | 205-231 | applyExpressions() 每帧写参 |
| expression-controller.ts | 260-271 | computeTargetValue() blend 计算 |
| expression-store.ts | 237-276 | set() 入口：resolve group → applyValue |
| expression-store.ts | 449-469 | applyValue(): 写值 + setTimeout 复位 |
| Model.vue | 434 | 注册 expression 为 'final' 插件 |
| Model.vue | 446-449 | hookUpdate 替换 motionManager.update |
| Model.vue | 547-563 | null 掉 expressionManager + eyeBlink |
| Model.vue | 574-577 | initExpressionController 调用点 |
| Model.vue | 588-624 | initExpressionController 实现 |
| motion-manager.ts | 147-199 | hookUpdate 三阶段插件管线 |
| motion-manager.ts | 512-517 | useMotionUpdatePluginExpression 插件 |
