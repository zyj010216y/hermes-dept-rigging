# U-NO 源码交付工作流（git 提交 → PR → Release，2026-08-08 实测）

用户要求「把 U-NO 修改推到 GitHub、打可下载版本、仓库私密」时按此流程。远程：`https://github.com/zyj010216y/U-NO.git`（私有，gh 已认证 zyj010216y）。默认分支 `dev`。

## 0. 多 checkout 核对（必做）

U-NO 存在**两个独立 clone**：
- `~/Desktop/U-NO`（主仓库，本会话工作区）
- `~/Desktop/codex项目列表/U-NO`（另一个完整 .git，其他聊天框可能在这改代码）

提交前必须核对两者状态一致：
```bash
cd ~/Desktop/U-NO && git status --porcelain | wc -l        # 应为 0
cd ~/Desktop/codex项目列表/U-NO && git rev-parse HEAD      # 应与主仓库一致
git status --porcelain | wc -l                             # 应为 0
git log --oneline origin/fix/...HEAD | head                # 无独有提交
```
两处指向同一远程、HEAD 一致 = 其他聊天框的修改已并入，无遗漏。

## 1. 皮套资源不入库（用户红线，每次都验证）

```bash
git ls-files | grep -E "\.moc3$|\.model3\.json$|\.exp3\.json$" | wc -l   # 必须 0
git diff --cached --name-only | grep -E "\.moc3$|\.model3\.json$|\.zip$" # 暂存后复查
gh api "repos/zyj010216y/U-NO/git/trees/<branch>?recursive=1" --jq '[.tree[] | select(.path | test("\\.(moc3|model3|exp3)$"))] | length'
```
- 真实皮套在 `~/Desktop/codex项目列表/皮套资源/`（仓库外）
- `.gitignore` 已忽略 `**/.cache/`（Cubism SDK 示例模型）+ `**/assets/live2d/models/*` + `**/assets/vrm/models/*`（VRM 按需下载+OPFS 缓存）——架构上就不该入库
- 仓库内只有 `__fixtures__/*.model3.json.txt` 测试数据（允许）

## 2. 提交（pre-commit 钩子坑）

```bash
git add -A
# 钩子执行 `pnpm nano-staged`，但 pnpm 不在 PATH → 直接报错
# 绕过：SKIP_SIMPLE_GIT_HOOKS=1 git commit -m "..."
```
⚠️ 改动文件必须**先单独验证** typecheck/eslint/vitest 通过再跳过钩子（本会话改动已验证 249 tests + TC/ESLINT 0，跳过是安全的）。

## 3. 分支策略与 PR

- 当前工作分支 `fix/frontend-bugs`（本地与 origin/dev 同步，0 领先）
- 推送新分支：`git push -u origin fix/frontend-bugs`
- 开 PR：`gh pr create --base dev --head fix/frontend-bugs --title ... --body ...`
- **用户偏好 squash 合并**（dev 历史干净）：`gh pr merge <n> --squash`
- 合并前查 `mergeable: MERGEABLE`；合并后 `git fetch origin` 核对 `origin/dev` 最新 sha

## 4. Release 构建 + 上传

```bash
cd apps/stage-tamagotchi
npx -y pnpm@10.33.0 run build:mac     # electron-vite build + electron-builder，约 10min
# 产物：dist/U-NO-<ver>-darwin-arm64.dmg + dist/U-NO-<ver>-arm64-mac.zip
cd ~/Desktop/U-NO
git tag v<ver> origin/dev && git push origin v<ver>
gh release create v<ver> --title ... --notes "..."        # 先建再传
gh release upload v<ver> dist/*.dmg dist/*.zip --clobber  # zip 偶发 404，重试即成功
```
- 版本号：`apps/stage-tamagotchi/package.json` 的 version（2026-08 = 0.11.3）；首次发布无历史 tag 可直接用
- **ad-hoc 签名**（无 CSC_LINK/CSC_NAME）：electron-builder 自动跳过签名，app 首启提示「无法验证开发者」→ 右键打开；README/Release notes 要写明
- Release 资产会混入之前会话的 x64 变体（latest-x64-mac.yml 等），arm64 用户下载 `-darwin-arm64.dmg` 即可
- 自动更新 feed（latest-*-mac.yml）随上传生成

## 5. 用户偏好（发布类操作）

- **合并/推送/发布前先问用户**（有副作用的大操作不擅自执行）；用户确认后直接执行
- 合并用 **squash**；仓库保持 **PRIVATE**（gh repo view 确认 isPrivate:true）
- 用户要「GitHub 能下载最新可用版本」= 打 Release 附构建产物，不是只要源码
