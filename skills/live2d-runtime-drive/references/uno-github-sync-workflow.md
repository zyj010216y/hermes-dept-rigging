# U-NO 源码同步 GitHub 工作流（2026-08-08 实测）

用户要求「把 U-NO 修改 git 到 GitHub、更新整个项目」时的完整流程。仓库：`zyj010216y/U-NO`（PRIVATE，gh 已认证）。

## 0. 双 checkout 陷阱（先核对，用户可能问「别的聊天框的修改也上传了吗」）

本机有 **两个 checkout，都是同一仓库的独立 .git**：
- `/Users/fee/Desktop/U-NO`（主工作目录）
- `/Users/fee/Desktop/codex项目列表/U-NO`（Codex 等聊天框可能在此改代码）

**核对方法**（回答「其他会话的修改是否已上传」）：
```bash
# 两处 HEAD 是否一致
cd ~/Desktop/U-NO && git rev-parse HEAD
cd ~/Desktop/codex项目列表/U-NO && git rev-parse HEAD
# 是否有未提交修改 / 独有提交
git status --porcelain | wc -l          # 应为 0
git log --oneline origin/fix/frontend-bugs..HEAD   # 空 = 无独有提交
```
两处 HEAD 一致 + 无未提交 = 其他聊天框的改动已并入当前提交，无遗漏。

## 1. 皮套资源不入库（用户硬性要求，每次提交前验证）

- `.gitignore` 已忽略：`**/.cache/`（Cubism SDK 示例模型）、`**/assets/live2d/models/*`、`**/assets/vrm/models/*`
- 真实皮套在 `~/Desktop/codex项目列表/皮套资源/`（仓库外）
- 提交前验证 tracked 模型文件 = 0：
```bash
git add -A && git diff --cached --name-only | grep -E "\.moc3$|\.model3\.json$|\.exp3\.json$"   # 应空
git ls-files | grep -cE "\.moc3$|\.model3\.json$|\.exp3\.json$"                                 # 应 0
```
- 推送后远程验证：
```bash
gh api "repos/zyj010216y/U-NO/git/trees/fix/frontend-bugs?recursive=1" \
  --jq '[.tree[] | select(.path | test("\\.(moc3|model3|exp3)$"))] | length'   # 应 0
```

## 2. pre-commit 钩子：pnpm not found → SKIP_SIMPLE_GIT_HOOKS=1

`.git/hooks/pre-commit` 执行 `pnpm nano-staged`，但 PATH 里没有裸 `pnpm`（只有 `npx -y pnpm@10.33.0` 包装）→ 提交报 `pnpm: command not found`。
**绕过**（钩子内置支持）：
```bash
SKIP_SIMPLE_GIT_HOOKS=1 git commit -m "..."
```
前提：改动文件已单独跑过 typecheck / eslint / vitest（本会话改动已验证，钩子跳过无风险）。

## 3. 提交策略（实测：分两个逻辑提交）

1. **驱动引擎修复单独一个 fix 提交**（本会话 6 文件 +326/-26：expression-controller / motion-manager / blink 插件 / Model.vue / 对应测试）——提交信息写清每个修复点
2. **其余历史改动一个 chore 提交**（测试补充、文档、删除死代码等）
3. 推送 + 开 PR：
```bash
git push -u origin fix/frontend-bugs
gh pr create --base dev --head fix/frontend-bugs \
  --title "fix(stage-ui-live2d): ..." --body "...（含验证数据 + 皮套资源说明）"
gh pr view 1 --json state,mergeable   # OPEN + MERGEABLE = 成功
```
- 分支关系核对：`git rev-list --left-right --count origin/dev...HEAD`（0 0 = 与 dev 同步）
- **合并动作留给用户**（网页点 Merge 或 `gh pr merge 1 --squash`），不擅自合并

## 4. 归档配套（用户习惯）

- 每次重大修复后更新 Obsidian `~/Documents/Obsidian/Hermes大脑/10-项目/U-NO/项目状态.md`（追加「已修复」段 + 验证数据）
- skill `live2d-runtime-drive` 同步更新排查根因段
