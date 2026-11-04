# DocGuard 2.0 方案（约束更新版）

**日期：2026-11-04** ｜ 状态：待团队确认

## 0. 约束变化与结论

| 约束 | 旧假设 | 新事实 |
|---|---|---|
| 团队语言 | C# / Avalonia | **C++ / Java / Python**，新语言只靠 AI 补漏 |
| "知名"门槛 | 数千星、评审严格 | **领域内几百星即可** |
| 方向 | 已定 | 未立项，可大刀阔斧改 |

**结论：原方案（Avalonia/C# + 只做壳）放弃；保留"文档预检"这个方向，重做为 Python CLI + 中文规范 + 转换保真校验。**

理由：
1. Python 是团队现有语言，且 `python-docx` 能直接检查 docx 的字体/样式/目录，这是"转换保真"的技术前提。
2. 几百星门槛让上游池从 2 个扩到 8 个以上，C/C++、Java、Python 各有人可去。
3. CLI + HTML 报告，8 周能出可用版本；GUI 不再是关键路径。

## 1. 一句话定位

> **DocGuard = 中文课程文档的质量门禁**：写 Markdown → 查规范 → 转 docx → 验保真 → 出报告。

不是"markdownlint 的图形界面"，而是补上通用工具不管的那一段。

## 2. 三个问题（重写）

| # | 问题 | 证据 | 通用工具为何不管 | 我们的做法 | 怎么算解决 |
|---|---|---|---|---|---|
| 1 | **中文排版不规范**：中英文间无空格、全角/半角标点混用、中文引号写成英文引号 | 学校模板、期刊投稿要求；pangu/zhlint 只解决空格 | markdownlint 规则面向英文 Markdown | 规则引擎：空格、标点、引号、数字单位，支持 `--fix` | 20 份真实文档，检出率与人工标注一致 ≥90% |
| 2 | **学术结构缺失**：图/表/公式编号不连续、正文引用与图表不对应、参考文献不符 GB/T 7714、标题层级跳跃 | 课程论文模板 | markdownlint 不含中文学术规则；pandoc-crossref 只管编号不管格式 | 结构规则集：编号连续性、引用存在性、参考文献格式、摘要/关键词 | 构造 15 个结构错误样例，全部检出 |
| 3 | **转换保真无法验证**：pandoc 转 docx 后字体/字号/行距/目录与模板不一致，用户肉眼才发现 | [CSDN 大量同类提问](https://ask.csdn.net/questions/9418159) | pandoc 只保证结构，不保证样式合规；没有工具做转换后校验 | 用 `python-docx` 解析产物，与模板逐项比对并报告差异 | 构造 10 类样式偏差，检出率 ≥90%，误报 ≤10% |

> 三个问题分别落在**输入（写法）→ 结构（组织）→ 输出（呈现）**三个环节，不是同一问题的三种说法。

## 3. 架构

```
docguard/
├─ cli.py              # check / convert / verify / report 四个子命令
├─ parser/             # Markdown → AST（markdown-it-py）
├─ rules/              # 规则引擎（可插拔，YAML 配置）
│  ├─ zh_punct.py      # 中文标点、空格、引号
│  ├─ structure.py     # 标题层级、图表编号、引用
│  ├─ reference.py     # 参考文献 GB/T 7714
│  └─ registry.py      # 规则注册与配置
├─ convert/            # pandoc 封装 + reference.docx
├─ verify/             # docx 保真校验（python-docx）
├─ report/             # HTML / JSON / 终端表格
└─ templates/          # 报告模板、规则集预设
```

| 模块 | 职责 | 谁做 |
|---|---|---|
| 解析 + 规则引擎 | Markdown AST、规则注册、中文规则 | 成员 1 |
| 结构规则 | 标题、图表编号、参考文献 | 成员 2 |
| 转换 + 保真校验 | pandoc 调用、docx 解析、差异报告 | 成员 3 |
| CLI + 报告 | 命令行、配置、HTML 报告、打包 | 成员 4 |
| 测试 + 文档 + 上游协调 | 测试用例、示例文档、README、PR 跟踪 | 成员 5 |

## 4. 技术选型

| 选择 | 理由 | 放弃的方案 |
|---|---|---|
| Python 3.11+ | 团队会；`python-docx` 生态无可替代 | Java（docx4j 重）、C++（ZIP+XML 手写） |
| markdown-it-py 1.4k★ | 纯 Python、AST 完整、插件机制 | 自己写解析器（不现实） |
| python-docx | 读样式/字体/段落/目录域 | 直接解 XML（易错） |
| typer / click | CLI 标准做法 | argparse（够用但啰嗦） |
| Jinja2 | HTML 报告模板 | 手拼字符串 |
| pandoc（外部可选） | 转换事实标准 | 自己生成 docx（工作量大、效果差） |

**pandoc 许可提醒**：GPL-2.0。作为外部命令调用没问题；**打包进安装包分发**会触发 GPL 义务，MVP 阶段不要打包，让用户自己装或检测提示。

## 5. MVP 范围（2026-12-31 前）

**做：**
- `docguard check`：中文标点 + 标题层级 + 图表编号 + 参考文献 4 类规则
- `docguard convert`：调用 pandoc，支持 `--reference` 模板
- `docguard verify`：字体、字号、行距、标题样式、目录 5 项检查
- `docguard report`：HTML 报告（问题列表 + 行号 + 修复建议）
- 配置文件 `docguard.yml`，可开关规则
- `fix` 自动修复与预览：空格 / 标点 / 引号（低风险），输出 `fixed.md`、`fixed.docx`、`diff.html`

**不做（写进 README）：**
- OCR
- 图形界面（二期，最多做一个本地 HTML 预览）
- 云端服务 / 账号体系
- 支持 docx → md 反向转换
- 打包 pandoc

## 6. 到 1 月的周计划

| 周 | 日期 | 任务 | 验收 |
|---|---|---|---|
| W1 | 11/04–11/10 | 立项、环境、spike（3 天验证可行） | 能解析 md 并输出 1 条规则结果 |
| W2 | 11/11–11/17 | 规则引擎 + 中文标点 5 条规则 + 终端报告 | `docguard check` 可用 |
| W3 | 11/18–11/24 | 标题/图表编号/参考文献规则 | 4 类规则齐 |
| W4 | 11/25–12/01 | pandoc 封装 + reference.docx + convert | md → docx 跑通 |
| W5 | 12/02–12/08 | verify：字体/字号/行距/标题/目录 | 能报告差异 |
| W6 | 12/09–12/15 | 修复引擎（安全项）+ changes.json | 能生成 fixed.md |
| W7 | 12/16–12/22 | diff 预览 + fixed.docx + 测试、README | 能对比、能安装 |
| W8 | 12/23–12/31 | 汇报 PPT、录屏、复盘 | 汇报定稿 |

## 7. 5 人 × 5 个上游 PR

| 成员 | 语言 | 上游仓库 | 星标 | 可做的 PR |
|---|---|---|---|---|
| 1 | Python | [Python-Markdown/markdown](https://github.com/Python-Markdown/markdown) | 4.3k | 文档、测试、小 bug |
| 2 | Python | [executablebooks/markdown-it-py](https://github.com/executablebooks/markdown-it-py) | 1.4k | 插件示例、文档、边界 bug |
| 3 | Java | [commonmark/commonmark-java](https://github.com/commonmark/commonmark-java) | 2.7k | bug、测试、文档 |
| 4 | C/C++ | [commonmark/cmark](https://github.com/commonmark/cmark) | 2.0k | 测试、文档、边界 bug |
| 5 | Python/Java | [hukkin/mdformat](https://github.com/hukkin/mdformat) 或 [vsch/flexmark-java](https://github.com/vsch/flexmark-java) | 829 / 2.6k | 插件、规则、文档 |

**备选上游**：markdownlint 6.4k（JS，只做文档/测试）、pandoc 46.8k（Haskell，只做文档）。

> 每人一个仓库，互不阻塞；语言尽量对口，AI 只用于补语法细节。

## 8. 论文角度

| 实验 | 设计 | 指标 |
|---|---|---|
| 规则覆盖对比 | 20 份真实课程文档，DocGuard vs markdownlint vs zhlint | 检出问题数、类型覆盖、误报率 |
| 保真检测 | 构造 10 类样式偏差 | 检出率、误报率 |
| 可用性 | 8–10 名同学试用 | 任务完成时间、主观评分 |

## 9. 风险

| 风险 | 应对 |
|---|---|
| pandoc 版本差异导致输出不一致 | 锁定版本，检测并提示 |
| 中文规则误报（如专有名词、代码块） | 白名单 + 代码块/行内代码跳过 |
| 5 人并行、接口不一致 | W2 先定 CLI 与报告 JSON schema |
| AI 生成的代码质量 | 每个模块必须有测试，PR 前跑 lint + 测试 |
| 规则太多做不完 | 4 类规则是上限，W6 冻结 |

## 10. 三天 spike（决定立项与否）

- **Day 1**：装 Python 3.11 + markdown-it-py，解析一份真实课程 md，打印标题树。
- **Day 2**：用 pandoc 转一份 docx，用 python-docx 读出正文字体/字号/行距。
- **Day 3**：拼一个最小 CLI：`check` 输出 1 条规则 + `verify` 输出 1 项差异 + HTML 报告。

三天跑通 → 立项；Day 2 卡住 → 砍掉"转换保真"，退化为纯规则检查工具。
