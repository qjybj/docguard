# 候选项目库

> 选题的"弹药库"。先看索引表，再对感兴趣的项目建卡片（`项目卡片模板.md`）。
> **数据快照：2026-11-04**，刷新命令见文末。

## 一、索引

| 方向 | 仓库 | 星标 | 语言 | 最近推送 | 开放 issue/PR | 许可证 | 贡献难度 | 本机可验证 |
|---|---|---|---|---|---|---|---|---|
| A | [langchain-ai/langchain](https://github.com/langchain-ai/langchain) | 148,983 | Python | 2026-11-04 | 707 | MIT | 中 | ✅ |
| A | [infiniflow/ragflow](https://github.com/infiniflow/ragflow) | 93,459 | Go | 2026-11-04 | 1,304 | Apache-2.0 | 中 | ✅ |
| A | [open-webui/open-webui](https://github.com/open-webui/open-webui) | 157,708 | Svelte | 2026-11-04 | 174 | 自定义 | 低–中 | ✅ |
| A | [continuedev/continue](https://github.com/continuedev/continue) | 36,405 | TypeScript | 2026-11-03 | 870 | Apache-2.0 | 中 | ✅ |
| B | [astral-sh/uv](https://github.com/astral-sh/uv) | 91,524 | Rust | 2026-11-04 | 3,039 | Apache-2.0 | 高 | ✅ |
| B | [astral-sh/ruff](https://github.com/astral-sh/ruff) | 50,422 | Rust | 2026-11-04 | 2,303 | MIT | 高 | ✅ |
| B | [pre-commit/pre-commit](https://github.com/pre-commit/pre-commit) | 15,682 | Python | 2026-11-03 | 26 | MIT | 低 | ✅ |
| C | [rime/librime](https://github.com/rime/librime) | 4,711 | C++ | 2026-11-04 | 160 | BSD-3-Clause | 高 | ✅ |
| C | [rime/weasel](https://github.com/rime/weasel) | 8,252 | C++ | 2026-10-31 | 279 | GPL-3.0 | 中–高 | ✅ |
| C | [rime/squirrel](https://github.com/rime/squirrel) | 6,505 | Swift | 2026-10-30 | 220 | GPL-3.0 | 高 | ❌ macOS |
| C | [hankcs/HanLP](https://github.com/hankcs/HanLP) | 36,535 | Python | 2026-10-25 | 12 | Apache-2.0 | 低–中 | ✅ |
| D | [apache/echarts](https://github.com/apache/echarts) | 67,676 | TypeScript | 2026-10-13 | 1,485 | Apache-2.0 | 中 | ✅ |
| D | [apache/superset](https://github.com/apache/superset) | 75,402 | Python | 2026-11-04 | 618 | Apache-2.0 | 中–高 | ✅ |
| E | [syncthing/syncthing](https://github.com/syncthing/syncthing) | 90,053 | Go | 2026-11-04 | 398 | MPL-2.0 | 中 | ✅ |
| E | [yjs/yjs](https://github.com/yjs/yjs) | 23,020 | JavaScript | 2026-11-02 | 160 | 自定义 | 中 | ✅ |
| F | [vuejs/core](https://github.com/vuejs/core) | 54,826 | TypeScript | 2026-11-04 | 945 | MIT | 中 | ✅ |
| F | [vitejs/vite](https://github.com/vitejs/vite) | 83,714 | TypeScript | 2026-11-04 | 836 | MIT | 中 | ✅ |
| F | [element-plus/element-plus](https://github.com/element-plus/element-plus) | 27,834 | TypeScript | 2026-11-03 | 1,177 | MIT | 低–中 | ✅ |
| F | [ant-design/ant-design](https://github.com/ant-design/ant-design) | 100,067 | TypeScript | 2026-11-04 | 1,146 | MIT | 中 | ✅ |
| F | [vueuse/vueuse](https://github.com/vueuse/vueuse) | 22,398 | TypeScript | 2026-10-31 | 404 | MIT | 低 | ✅ |
| F | [unocss/unocss](https://github.com/unocss/unocss) | 18,989 | TypeScript | 2026-11-03 | 116 | 待核 | 中 | ✅ |

**新手标签速查（F 方向，建议优先从这里挑 PR）**

| 仓库 | 标签 |
|---|---|
| vuejs/core | `good first issue`、`easy to merge`、`help wanted` |
| vitejs/vite | `good first issue`、`help wanted` |
| element-plus/element-plus | `Contribution::Good For First Time Contributor`、`Contribution::Help Wanted` |

GitHub 搜索语法：`repo:element-plus/element-plus is:issue is:open label:"Contribution::Good For First Time Contributor"`

说明：
- **开放 issue/PR** 是 GitHub 的 `open_issues_count`，含 PR，不等于"待解决 bug"。
- **贡献难度** 是综合判断：构建成本、代码规模、评审严格度、是否有 good first issue。
- **许可证** 为 `NOASSERTION` 的项目（open-webui、yjs）需读 `LICENSE` 原文，商用/再分发前确认。

## 二、怎么用

1. 按方向筛出 2 个候选。
2. 对每个候选克隆到 `D:\Projects\upstream\`（**不要**放进本仓库），按 `contributions/上游环境.md` 记录构建过程。
3. 花 2 小时读：`CONTRIBUTING`、最近 20 个 merged PR、带 `good first issue` 标签的 issue。
4. 填项目卡片，给出"是否值得投入"的结论。
5. 只有通过试水的项目才进入 ADR-002。

## 三、卡片命名

`research/候选项目库/<owner>-<repo>.md`，例如 `rime-weasel.md`、`pre-commit-pre-commit.md`。

## 四、刷新数据

在 PowerShell 中执行（需能访问 api.github.com）：

```powershell
$repos = @('rime/weasel','rime/librime','pre-commit/pre-commit')
foreach ($r in $repos) {
  $j = Invoke-RestMethod "https://api.github.com/repos/$r" -Headers @{ 'User-Agent'='oss-course' }
  "{0} | {1} stars | {2} | pushed {3} | open {4} | {5}" -f `
    $r, $j.stargazers_count, $j.language, $j.pushed_at.Substring(0,10), $j.open_issues_count, $j.license.spdx_id
}
```

`good first issue` 数量：

```powershell
$q = [uri]::EscapeDataString('repo:rime/weasel label:"good first issue" state:open')
(Invoke-RestMethod "https://api.github.com/search/issues?q=$q" -Headers @{ 'User-Agent'='oss-course' }).total_count
```
