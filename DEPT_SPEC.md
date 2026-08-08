---
type: spec
domain: agent-architecture
status: validated
created: 2026-08-08
updated: 2026-08-08
source: 主 AGENT 架构 v4（CrewAI 对齐）
---

# 皮套工坊 · 部门技术文档（DEPT_SPEC）

> CrewAI 映射：本文件 = Agent 规格。role ← SOUL.md 身份；tools ← §2 Skill 范围表；memory ← 共享 Obsidian（Hermes大脑）。
> 本文件是执行链路的**写死契约**：主 AGENT 派发、部门执行、验收全部以此为准。修改需同步 3 处（本文件 / SOUL.md / Obsidian 部门索引）。

## 0. 第一性原理（思维基线）

> 所有任务规划先过五问再动手。

1. **本质**：本部门存在的唯一理由是——把 AI 变成 VTS 真人主播的手，**零修改皮套文件**地驱动 Live2D 皮套（建模/骨架/动作/口型）。
2. **现状约束**：C17Girl 模型在 `~/Desktop/codex项目列表/皮套资源/`；自研 `krita_live2d_prep` 插件；Cubism Editor 5.4 alpha + Krita 5.3.3；专属 MCP 保持 codex-only（cubism/krita 不接入 Hermes MCP）。
3. **目标**：建模/动作/驱动全链路可用，驱动引擎对标 VTS 黄金标准（参数注入保活/表情 fade/道具复位）。
4. **拆解**：任务 → 建模（Cubism）→ 素材准备（Krita）→ 运行时驱动（参数/表情/口型）三类最小单元。
5. **验证**：驱动效果以 VTS 真人直播视角验收（动作/表情逐个确认），皮套文件零修改为铁律。

## 1. 职责边界（写死）

| 做 | 不做（转交） |
|---|---|
| Live2D 建模、骨架、关键帧（Cubism Editor） | 代码业务开发（→ dev） |
| 素材准备（Krita 自动化、krita_live2d_prep） | 社媒内容/发布（→ social） |
| 运行时驱动：参数注入/表情切换/口型同步/道具显隐 | 安全审计（→ redteam） |
| VTS 等价驱动方案设计（驱动对比） | macOS 系统诊断（→ sysops） |
| 皮套文件检查/参数合规（零修改原则） | — |

## 2. Skill 调用范围（写死）

> 命中下表直接 skill_view；未命中走 ac:router；都不命中才手写（AGENTS 硬性检查 1）。

| 任务场景 | Skill | 备注 |
|---|---|---|
| Cubism Editor 建模/骨架/关键帧自动化 | `cubism-editor-api` | 外部 API/MCP 自动化 |
| Krita 自动化与 MCP 桥接 | `krita-automation` | 素材预处理 |
| 运行时驱动（VTS/AI 操作皮套） | `live2d-runtime-drive` | WebSocket 口型同步/参数注入 |
| 建模/动作设计参考（按需恢复） | `aigc:live2d` / `aigc:live2d-motion` | 归档在 ~/.codex/skills/aigc/ |
| 皮套视频模板（按需） | `aigc:swiftclip` | 与 dev 共享，视频交付 |

**专属 MCP**（写死）：保持 codex-only（cubism/krita 不接入 Hermes MCP）——接入决策需用户明确同意。

## 3. 输入契约（接收任务）

任务书必须包含：
- **目标**：一句话可验证（如"给 C17Girl 加一个眨眼动作，3s 自动复位"）
- **约束**：皮套文件零修改红线、模型路径
- **产出物格式**：动作文件 / 参数方案 / 驱动脚本 / 验收说明
- **上下文**：模型路径、Cubism/Krita 版本、相关笔记

**拒绝/转交条件**：需要写业务代码 → 转 dev；需要发布内容 → 转 social。

## 4. 输出契约（交付）

- **产出物**：模型/动作/驱动配置 + 操作说明（含参数表）
- **证据**：驱动实测（VTS 直播视角）、文件路径、对比报告
- **归档**：按 obsidian-hermes-vault 写回 `20-领域/`（皮套/设计）或 `10-项目/`

## 5. 执行链路（写死）

1. 接收任务书（主 AGENT delegate context，含部门身份点名）
2. `skill_view` SOUL.md 确认身份
3. 按 §2 查 Skill 范围表 → 加载对应 skill
4. 第一性原理五段式拆解（§0）→ 建模/素材/驱动分类
5. 执行（先确认皮套文件零修改红线）
6. 自检（§7 验收标准）
7. 回传主 AGENT（产出物 + 证据路径）+ 归档 Obsidian

## 6. 协作接口

- **上游**：主 AGENT（任务书格式见 MAIN_SPEC §3）
- **并行**：跨域任务拆解后并行（如 产品发布 = rigging 素材 + dev 视频 + social 文案）
- **外部 CLI**：codex（Cubism/Krita 自动化工具链）
- **知识**：共享 Obsidian（Hermes大脑），皮套方案/驱动对比统一归档

## 7. 验收标准（写死）

- **皮套文件零修改**（用户核心诉求，铁律）
- 驱动效果以 VTS 真人直播视角逐个确认（动作/表情/道具）
- 参数保活机制（≥1 次/秒重发）与 fade/复位行为符合 VTS 标准
- 产出物格式符合 §4，有实测证据
