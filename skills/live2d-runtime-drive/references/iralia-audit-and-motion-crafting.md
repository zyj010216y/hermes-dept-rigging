# 伊拉利娅皮套：完整性审计 + 无 Editor 动作制作实测（2026-08-08）

## 皮套位置（多版本）

| 版本 | 路径 | 状态 |
|---|---|---|
| 主版本（VTS 原始导出） | `~/Desktop/皮套资源/魔力女巫伊拉利娅/伊拉利娅完整版/伊拉利娅/` | ✅ 完整 |
| zip | 同目录 `伊拉利娅完整版.zip`（34.8MB） | ✅ unzip -t 无错误 |
| w932 副本 | `~/Desktop/皮套资源/w932/魔力女巫伊拉利娅/`（只有 zip） | ✅ |
| AIRI 兼容版 v2 | `~/Documents/小红书运营/伊拉利娅_AIRI兼容版_v2/` | ✅ 26 引用全在 |
| AIRI 兼容版 v3 扁平路径 | `~/Documents/小红书运营/伊拉利娅_AIRI兼容版_v3_扁平路径/` | ✅ 26 引用全在 |
| AIRI 适配 4096 优化版 | `~/Documents/小红书运营/伊拉利娅_AIRI适配_4096优化版/伊拉利娅完整版/伊拉利娅/` | ✅ 26 引用 + vtube 引用全在 |

## 模型关键数字

- moc3: 2.5MB，magic `MOC3` + version 3 = **Cubism 4.0**
- 参数总数：**373**（moc3 == cdi3，无隐藏参数）；范围 min=-45/max=360，297 个参数 max>1
- ArtMesh：**748 个**，顶点总数 25439，纹理仅 1 张（`白猫大魔女.8192/texture_00.png` 33.6MB）
- 部件名：moc3 里以 `ArtMeshXXX_Skinning` ASCII 形式存储（可 strings 提取；**无 UTF-8 中文名**，UTF-16 扫描全是乱码误报，别走这条路）
- cdi3 参数名规律：`Param41 帽子` / `Param91 魔法书` / `Param101 法杖` / `Param71 惊讶` / `Param67 生气` / `Param95-99 书页` / `Param83/84 左腿前后/右腿前后`；GroupId 分布：ParamGroupN = 旋转组（ArtMesh 专用），无 Group = 道具/表情开关

## vtube.json 热键分布（22 个）

- `ToggleExpression` ×21（每表情热键=单参数 exp3，如 expression1.exp3.json = `Param71=1 Add`）
- `RemoveAllExpressions` ×1（Name/File 均空，过滤掉）
- `TriggerAnimation` ×**0** —— 皮套本身无动作热键，只有待机 `Scene1.motion3.json`（IdleAnimation，8s Loop，33 曲线）
- `IdleAnimationWhenTrackingLost` 空字符串 —— VTS 导出时未设置失焦动画，不是文件丢失

## Scene1.motion3.json 揭示的驱动通道

待机动画实际驱动了 `Param_Angle_Rotation_N_ArtMesh488`（45°/-45°/-20.858°/16.391° 常量）和 `_ArtMesh452`（含 4.3-4.567s 摆动段，-8.977→5.029→0.846）——**证明部件级旋转参数运行时有效**，是手写动作 motion3 的直接模板。

## 手写「挥手」motion3 方案（待执行）

1. 定位手臂 ArtMesh：运行时注入 `Param_Angle_Rotation_1_ArtMeshXXX=45°` 逐个截图（或几何推断包围盒）
2. 生成 wave.motion3.json：曲线驱动目标 ArtMesh 的 rotation 参数 0→45→-45→45→-45→45→0（约 2.4s）
3. 注册进 model3.json Motions（或 vtube 桥）→ `playMotion({group:'wave'})` 可播

## 审计脚本要点（可复用）

- model3/vtube 引用完整性：python 遍历 FileReferences + Hotkeys[].File 逐一 stat
- moc3 解析：`~/Desktop/codex项目列表/皮套资源/tools/parse_moc3.py`（读 counts/范围/顶点数；读不出部件名——部件名用 strings 扫 ASCII）
- 注意：cdi3 的 Parameter 对象只有 `{Id, GroupId, Name}`，min/max 在 moc3 二进制（offset 51=pmax / 52=pmin / 53=pdef）
