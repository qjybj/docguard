# 方向 1 评估：DocGuard 课程文档预检工具

**评估日期：2026-11-04**

> **约束更新（同日）**：团队语言为 C++ / Java / Python，"知名"门槛降至领域内几百星。
> 本评估结论不变（改造后采用），但技术栈由 Avalonia/C# 改为 **Python CLI**，上游池扩到 8 个以上。
> 具体见 [DocGuard2.0方案.md](DocGuard2.0方案.md)。

## 结论先行

| 项 | 结果 |
|---|---|
| 判定 | **改造后采用**（现状 3.1 / 4.0，改造后约 3.8） |
| 方向 | ✅ 对。文档生态资料多、工具类、每天能用，符合"新手友好、不扎新坑" |
| 项目定义 | ⚠️ 目前是"两个 CLI 的壳"，三个问题不成立，论文会写空 |
| 技术栈 | ⚠️ Avalonia/C# 是全新栈，8 周内风险最高的一环 |
| 上游 PR | ⚠️ 最大风险。pandoc 是 Haskell，markdownlint 单人维护，"超多 good first issue"不成立 |

---

## 一、事实核查（2026-11-04）

| 仓库 | 星标 | 语言 | 最近推送 | 开放 issue | 许可证 | 判断 |
|---|---|---|---|---|---|---|
| [DavidAnson/markdownlint](https://github.com/DavidAnson/markdownlint) | 6,415 | JavaScript | 2026-11-04 | 84 | MIT | 活跃，但盘子不大 |
| [jgm/pandoc](https://github.com/jgm/pandoc) | 46,796 | Haskell | 2026-11-04 | 1,062 | GPL-2.0 | 活跃，门槛高 |
| [igorshubovych/markdownlint-cli](https://github.com/igorshubovych/markdownlint-cli) | 1,102 | JavaScript | 2026-11-03 | 24 | MIT | 活跃，但"知名"存疑 |
| `markdownlint/markdownlint-cli` | — | — | — | — | — | **仓库不存在**，正确的在 `igorshubovych` 名下 |
| AvaloniaUI/Avalonia | 未核实 | C# | — | — | MIT | 项目本身活跃，但 API 限额未取数 |

**结论：没过时。** 两个核心项目评估当天都有提交。

**三处需要纠正**

1. `markdownlint/markdownlint-cli` 不存在，应为 `igorshubovych/markdownlint-cli`；另外还有 `DavidAnson/markdownlint-cli2`，两套 CLI 别混用。
2. "超多 good first issue" 不准确：markdownlint 全部开放 issue 只有 84 个，markdownlint-cli 只有 24 个。good first issue 是其中一小部分（API 限额，未拉精确数）。
3. "文档类 PR 合并率极高" 只对一半：markdownlint 由 DavidAnson 单人维护，风格不符会被拒；pandoc 由 jgm 维护，要求高且要 Haskell 测试。

---

## 二、与课程硬约束的匹配

课程要求：**5 人，每人至少 1 个知名项目 merged PR，团队合计 ≥5**。

| 环节 | 判断 |
|---|---|
| 候选上游数量 | 真正"知名"的只有 markdownlint（6.4k）和 pandoc（46.8k）两个；markdownlint-cli（1.1k）可能不算 |
| pandoc 可贡献性 | 语言是 Haskell。新手能做的只有文档、示例、Lua filter、测试用例；改核心不现实 |
| markdownlint 可贡献性 | JS，可改规则/文档/测试；但单人维护，评审主观，容易来回 |
| 5 人分摊 | 5 个人挤 2 个项目，其中 1 个还是 Haskell —— **这是最大风险** |
| 第 5 人 | 你只列了 4 个开发角色，第 5 个组员没有位置 |

> 结论：把"5 个 merged PR"押在 pandoc + markdownlint 上，成功率中等偏低。必须扩大上游池，或让部分成员去同生态的其他知名项目。

---

## 三、项目本身的四个硬伤

### 1. 薄壳问题（最致命）

markdownlint 负责查语法，pandoc 负责转换，DocGuard 做的是"编排 + 展示 + 打包"。如果三个问题写成：

- 没有图形界面 → 体验问题
- 没有批量转换 → 体验问题
- 没有检查报告 → 体验问题

**这三个都不是领域问题，是"别人没做整合"**。答辩时老师一句"这不就是写个脚本调两个工具吗"就很难接。

### 2. 差异点缺失

已有一堆同类：

- [md-to-word-docx](https://pypi.org/project/md-to-word-docx/)、[wordformat](https://pypi.org/project/wordformat/1.5.0/)：md → docx
- markdownlint-cli2：批量、配置、并行
- VS Code markdownlint 插件：实时可视化
- pandoc 本身 + reference.docx：模板化输出

你必须先回答：**同样的事，为什么用你的？**

### 3. 技术栈错配

团队现有基础是 C++/Java/Python，Avalonia 是 C# + XAML 全新栈。8 周内要同时学：XAML 布局、数据绑定、拖拽、进程调用、跨平台打包。

而 CLI 核心用 Python 或 Node，一周就能跑通。**GUI 应该是二期，不是 MVP。**

### 4. 依赖脆弱（会吃时间，但不是亮点）

| 坑 | 说明 |
|---|---|
| PATH | 用户没装 pandoc/markdownlint 就废了，要么检测引导，要么打包 |
| 版本漂移 | 不同 pandoc 版本输出不同，规则行为也不同，必须锁版本 |
| 输出解析 | markdownlint 有 `--json` 可解析；pandoc 的错误输出不结构化，只能靠退出码和 stderr |
| 编码 | Windows 下 GBK/UTF-8 混用，中文路径、中文文件名容易乱码 |
| 体积与许可 | 打包 pandoc（GPL-2.0）要注意分发合规；不打包则要用户自己装 |

---

## 四、评分

| 维度 | 权重 | 现状 | 改造后 | 说明 |
|---|---|---|---|---|
| 方向匹配 | 15% | 5 | 5 | 文档生态资料多，工具每天可用 |
| 问题真实性 | 20% | 2 | 4 | 现状是功能罗列，不是问题 |
| 上游可行性 | 25% | 3 | 3 | 上游池小、pandoc 门槛高 |
| 8 周出初版 | 20% | 3 | 4 | 改 CLI 先行可提速 |
| 团队分工 | 10% | 3 | 4 | 补第 5 人角色 |
| 论文可写性 | 10% | 3 | 4 | 需设计对比实验 |
| **加权总分** | | **3.10** | **≈3.80** | 落在"改造后采用" |

---

## 五、改造建议

### 1. 把"三个问题"换成中文课程文档的真实缺口

markdownlint 管不了的，才是你的空间：

| # | 问题 | 证据 | 现有工具为何不管 |
|---|---|---|---|
| 1 | **中文排版规范**：中英文混排空格、全角/半角标点、中文引号、数字与单位 | 学校模板、期刊要求 | markdownlint 规则面向英文 Markdown |
| 2 | **学术结构规范**：图/表/公式编号（图 1-1）、参考文献 GB/T 7714、标题层级 | 课程论文模板 | 通用 linter 不含中文学术规则 |
| 3 | **转换保真**：pandoc 转 docx 后字体/字号/行距/目录与模板不一致 | [CSDN 大量同类提问](https://ask.csdn.net/questions/9418159) | pandoc 只保证结构，不保证样式合规 |

这三条是**领域问题**，有证据、有边界、可验证，且能撑起论文第 3 章。

### 2. 重新定位

> **DocGuard = 中文课程文档的质量门禁**：可插拔规则引擎（内置中文学术规则）+ 转换保真校验 + 一键报告。

不是"markdownlint 的 GUI"，而是"补上通用工具不管的那一段"。

### 3. 技术栈

- **MVP**：CLI + HTML 报告（Python 或 Node，团队现成技能）
- **二期**：GUI。若坚持 Avalonia，先用 3 天做 spike：窗口 + 拖拽 + 调一次外部进程。跑不通就换 Tauri/Web。
- **砍掉 OCR**：与主线无关，纯粹加戏。

### 4. 上游 PR 分配（5 人）

| 人 | 上游 | 可做的 PR |
|---|---|---|
| 1 | markdownlint | 规则文档、测试用例、示例修正 |
| 2 | markdownlint | 规则边界 bug、中文相关 issue |
| 3 | markdownlint-cli / cli2 | CLI 参数、文档、错误信息 |
| 4 | pandoc | 文档、示例、Lua filter、中文转换问题复现 |
| 5 | remark / markdown-it / Vale | 插件、规则包、文档 |

> 不要 5 个人都去 pandoc。pandoc 只留 1 人做文档类，别指望 Haskell 代码 PR。

### 5. 命名

`DocGuard` 在 PyPI 已被占用（[docguard](https://pypi.org/project/docguard/)、[docguard-scanner](https://pypi.org/project/docguard-scanner/)）。公开发布前改名，或在名字里加限定（如 `docguard-md`、`DocLint`）。

---

## 六、需要你确认

1. 团队里有人会 C# / XAML 吗？如果没有，GUI 必须后置。
2. 第 5 个组员负责什么？测试 + 文档 + 上游协调？
3. 老师对"知名项目"的线在哪？1.1k star 的 markdownlint-cli 算不算？
4. 还有没有其他方向要一起比较？有的话我按同一套标准评，最后做横向打分。
