# 开源课程项目 · 工作库

> 课程最终汇报项目。目标不是"做一个作业"，而是走完一次完整的开源实践：
> **扎根活跃项目贡献 PR → 从真实痛点中定义 3 个问题 → 自建项目解决 → 完善为可长期维护的项目 → 论文与答辩**。

## 当前状态

| 事项 | 状态 | 位置 |
|---|---|---|
| 选题 | 🟢 DocGuard 2.0 已定稿（ADR-001） | `docs/01-选题/决策记录.md` |
| 共享仓库 | ✅ [qjybj/docguard](https://github.com/qjybj/docguard)（私有） | `docs/02-计划/团队接入指南.md` |
| 上游项目贡献 | ⬜ 团队 5 人各 ≥1 merged；个人保底 1、目标 2 | `contributions/` |
| 初版汇报 | ⬜ 截止 **2026-12-31** | `docs/02-计划/路线图.md` |
| 项目完成 | ⬜ 2027-02 ~ 05 | `docs/02-计划/路线图.md` |
| 论文 | ⬜ 未开始 | `docs/03-论文/` |
| 答辩 | ⬜ 未开始 | `docs/04-答辩/` |
| GitHub 推送 | ⚠️ 网络不稳，方案待选 | `contributions/GitHub访问.md` |
| 项目骨架 | 🟢 `check` / `fix` / `verify` 可用（15 条规则 / 57 个测试） | `src/docguard/` |

## 四阶段路线

| 阶段 | 目标 | 关键产出 | 对应目录 |
|---|---|---|---|
| P1 扎根 | 选定方向，读懂 1–2 个上游项目，提交并合并 PR | 上游分析笔记、merged PR、贡献日志 | `research/`、`contributions/` |
| P2 立题 | 从上游 issue / 使用体验中提炼 3 个真实问题 | 问题清单、可行性论证、方案对比 | `research/三个问题.md` |
| P3 自建 | 实现 MVP 并迭代到可用 | 可运行项目、README、测试、Release | `src/` |
| P4 收尾 | 完善为长期可维护项目，写作与答辩 | 论文、答辩 PPT、路线图与治理文件 | `docs/03-论文/`、`docs/04-答辩/` |

各阶段的周次、里程碑和验收标准见 `docs/02-计划/路线图.md`。

## 目录导航

```
oss-course/
├─ README.md                 本文件：总览与导航
├─ .gitignore
├─ docs/
│  ├─ 00-课程要求与评分.md    课程硬性要求、评分标准、待确认事项
│  ├─ 01-选题/               选题工作台、候选方向、决策记录
│  ├─ 02-计划/               路线图、周报模板
│  ├─ 03-论文/               论文提纲与写作素材
│  └─ 04-答辩/               答辩提纲与演示脚本
├─ research/
│  ├─ 候选项目库/            候选上游项目索引 + 项目卡片
│  └─ 三个问题.md            问题定义标准与候选问题
├─ contributions/            PR 追踪表、贡献日志、上游环境搭建记录
├─ src/docguard/             DocGuard 源码（check 已可运行）
├─ notes/                    技术笔记、阅读笔记
└─ assets/                   截图、架构图、演示素材
```

## DocGuard 快速开始

需要 Python 3.11+（`py -0p` 查看已装版本）。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

docguard check examples/demo.md
docguard fix examples/demo.md -o out --preview --toc --reference templates/reference.docx
docguard verify out/demo.fixed.docx
docguard gui
pytest
```

如果激活脚本被执行策略拦截，改用绝对路径调用：

```powershell
.\.venv\Scripts\python.exe -m docguard check examples/demo.md
.\.venv\Scripts\python.exe -m pytest -q
```

## 打包成 exe

给没有 Python 的电脑（比如答辩现场）用：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

产物 `dist\DocGuard.exe`，双击运行。

**注意**：exe 不含 pandoc。`check` / `fix` / `verify` 都能用；只有“生成 Word 预览”需要本机装有 pandoc（或设置 `PANDOC` 环境变量）。

输出示例：

```text
examples\demo.md: 11 个问题

行:列  规则    描述
-----------------------------------------------------
1:1    ST-004  未找到参考文献章节（课程报告通常需要）
1:1    ST-005  未找到摘要（课程报告通常需要）
1:1    ST-005  未找到关键词（课程报告通常需要）
3:1    ZH-005  标题后建议空一行
4:2    ZH-001  中英文之间建议加空格
4:8    ZH-001  中英文之间建议加空格
5:3    ZH-003  中文内容建议使用中文引号“”
6:9    ZH-004  行尾有多余空格
7:1    ST-001  标题层级从 2 跳到 4，建议补一级
7:1    ZH-005  标题前建议空一行
7:1    ZH-005  标题后建议空一行
```

已实现 5 条中文排版规则（ZH-001~005）、5 条结构规则（ST-001~005）和 5 项保真校验（CV-001~005）。
编号与状态见 `docs/规则清单.md`；设计说明见 `docs/01-选题/自动修复与预览设计.md`。

## 工作约定

1. **一切结论进仓库**：方向对比、放弃的理由、踩过的坑都写进 `docs/`，不留在聊天记录里。
2. **提交信息**用 `type(scope): 描述`，如 `docs(topic): 补充候选方向评分`、`feat(cli): 支持增量检查`。
3. **每周一份周报**（`docs/02-计划/周报模板.md`），答辩时的过程材料直接从这里取。
4. **不刷 PR**：每个 PR 对应一个真实 issue 或明确改进，遵守上游 `CONTRIBUTING`。
5. **大文件不入库**：依赖、构建产物、模型权重、数据集走 `.gitignore` 或外部存储。

## 边界与风险

- 涉及本机环境（升级 Git/Python/Node、安装全局 CLI、改 PATH、动 DSH 运行环境）的操作，**先说明影响再执行**。
- 远端仓库、账号、Token 相关操作，**先讨论再执行**。
- 上游贡献以"能合并、能讲清楚"为准，不追求数量。
