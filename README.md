# FidelityGate

> **Markdown→DOCX 保真归因与最小修复。**
> 不只报“字体不对”，而是解释它来自 `docDefaults`、样式继承、主题字体还是局部覆盖，并把同类问题压缩成少数可执行的修复动作。

**曾用名：DocGuard（2026-12 项目更名为 FidelityGate）。** 原仓库名与 `raccioly/docguard` 冲突；新名字强调项目真正专注的层次：转换保真（fidelity）与质量门禁（gate）。

> GitHub 仓库当前仍以 `qjybj/docguard` 公开（仓库改名待完成）；目标地址为 `qjybj/FidelityGate`，旧地址在改名后会自动重定向。

## 为什么不是“又一个 Markdown 转 Word 工具”

2026 年，Markdown→规范 Word 和 Word 格式检查都已经有成熟项目：`pandoc`、`md-to-word`、`texere`、`edgemint`、`WordFormat`、`GoodPaper`、`limae` 等。继续堆功能（更多规则、更多转换格式、更多 Agent 集成）没有意义。

FidelityGate 选择更窄的一层：**转换链路上的诊断层**。

1. **模板体检**：在转换前发现主题字体残留、Body Text / First Paragraph 与 Normal 不一致、必需样式缺失、样式继承循环等风险。
2. **保真归因**：`verify` 不只看最终值，还给出 `ValueSource`：这个值实际来自哪个样式、主题属性或 `docDefaults`，以及它影响了多少段。
3. **根因压缩**：`repair-plan` 把同一来源的多个问题合并成根因组，再用集合覆盖选出成本最低的动作集，输出“|问题| 段落问题 → |动作| 个修复动作”以及每个动作覆盖了哪些 Finding。
4. **最小模板修复**：`template-fix` 把主题字体物化为显式字体、统一正文样式，并先备份模板再写回。

一个典型场景：132 个段落正文变成 11pt，实际上只需改参考模板的 Body Text 样式一处；另有 4 个 run 级覆盖才需要单独处理。

## 功能列表（0.6.0 MVP）

| 命令 | 作用 |
|---|---|
| `check` | 检查 Markdown 中文排版（ZH-001~005）与结构（ST-001~005） |
| `fix` | 自动修复 L1 规则，生成 fixed.md / changes.json / diff.html |
| `fix --preview` | 套用 reference.docx 调用 pandoc 生成 Word 预览（需要本机 pandoc） |
| `verify [--explain]` | 校验 docx 的正文/标题/行距/目录与 run 级直接覆盖，并给出根因、来源与建议动作 |
| `repair-plan` | 把保真 Findings 压缩成最小成本的动作集（JSON 或文本） |
| `template-check` | 对 `reference.docx` 做转换契约体检（TPL-001~004） |
| `template-fix` | 加固模板：主题字体物化、正文样式统一、备份后写回 |
| `style-benchmark` | 样式保真基准：模板变体 × 样式探针 × pandoc 版本，输出通过/失败矩阵、JSON/HTML 报告与 baseline |
| `gui` | Tkinter 简易桌面界面 |

> 0.5.0 引入 `verify`、`repair-plan`、`template-check`、`template-fix` 诊断层；0.6.0 新增 CV-006，覆盖 run 级直接格式与字符样式；原有 `check`/`fix`/`verify` 行为保留兼容。

## 当前研发方向（Issues）

- [#10 保真归因：覆盖 run 级直接格式与字符样式](https://github.com/qjybj/docguard/issues/10) — **已实现于 v0.6.0（@qjybj）**
- [#11 repair-plan v2：动作覆盖与最小修复集](https://github.com/qjybj/docguard/issues/11) — **已合并（PR #15，待发布）**
- [#12 style-fidelity 基准：模板 × 样式 × pandoc 版本](https://github.com/qjybj/docguard/issues/12) — **已实现（本分支，待评审）**
- [#13 template-check 扩展：页面、页眉页脚、编号与样式覆盖](https://github.com/qjybj/docguard/issues/13)
- [#14 可追溯转换：Markdown 行号 ↔ DOCX 段落](https://github.com/qjybj/docguard/issues/14)

## 快速开始

需要 Python 3.10+。当前 MVP 没有发布到 PyPI，请从仓库安装：

```powershell
# 当前公开地址；改名后旧地址会自动重定向
git clone https://github.com/qjybj/docguard.git FidelityGate
cd FidelityGate
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 1. 检查、修复 Markdown

```powershell
fidelitygate check examples/demo.md
fidelitygate fix examples/demo.md -o out --apply
```

### 2. 生成 Word 预览

```powershell
fidelitygate fix examples/demo.md -o out --preview --toc --reference templates/reference.docx
```

需要本机安装 pandoc（或设置 `PANDOC` 环境变量）。

### 3. 保真校验与归因

```powershell
fidelitygate verify out/demo.fixed.docx --explain
```

输出示例：

```text
out/demo.fixed.docx: 1 个问题

  12:1   CV-002  正文字号应为 12pt，实际为 11pt（128 段；来源：Body Text）
       cause: template_style
       evidence: source=Body Text; kind=template_style; count=128; theme_attr=-
       action: 修改参考模板样式 Body Text：设置字号为 12pt
```

### 4. 生成最小修复计划

```powershell
fidelitygate repair-plan out/demo.fixed.docx --json
```

输出结构包含 `total_paragraph_issues`、`root_causes`、`actions`，v2 新增 `findings`、`covered_findings`、`uncovered_findings`、`total_cost`、`candidates_evaluated` 与 `cost_model`。

每个动作带 `cost` 与 `covered_findings`：一个动作可以覆盖多个根因组。例如三个正文样式都残留同一主题字体时，计划不会给出三条“改样式”，而是一条主题动作：

```text
报告.docx: 4 个段落问题 → 1 个修复动作（总成本 3，评估 6 个候选）

[A1] reference_template / theme:minorEastAsia / font  fixes=4  cost=3  rules=CV-001
    修改参考模板主题属性 minorEastAsia：把字体物化为 宋体（影响整篇文档，需先确认其他样式）
    覆盖：F1,F2,F3
```

**成本模型**（数值越小越优先）：`reference_template` / `conversion` = 1；`source` = 2 + 每处 1；`output` = 4 + 每处 1；主题动作额外 +2（影响整篇文档）。选择器是确定性贪心集合覆盖：每轮取“成本 / 新覆盖 Finding 数”最小的候选，平手时优先覆盖更多 Finding，因此同样的输入永远得到同样的计划。

### 5. 转换前先做模板体检

```powershell
fidelitygate template-check templates/reference.docx
fidelitygate template-fix templates/reference.docx --apply
```

`template-fix --apply` 会先写入 `templates/reference.docx.bak`，再覆盖模板。

## 6. 样式保真基准（style-fidelity）

`verify` 回答"一个 docx 哪里不对"，`style-benchmark` 回答"一个模板变体在某个 pandoc 版本下，哪些样式约定真的生效"。

```powershell
fidelitygate style-benchmark --out out/style-fidelity
fidelitygate style-benchmark --check               # 与 baseline 比较，有回归或阈值越界返回 1
fidelitygate style-benchmark --update-baseline     # 把当前矩阵写成 baseline
fidelitygate style-benchmark --oracle com          # 额外用 Word COM 交叉验证字体/字号
fidelitygate style-benchmark --pandoc 3.13=D:\tools\pandoc\pandoc.exe `
                             --pandoc 2.19=C:\tools\pandoc-2.19\pandoc.exe
```

- **样例**：`benchmarks/style-fidelity/samples/` 里 3 份 Markdown（正文、标题、表格/题注/代码/目录）。转换统一带 `--toc`，所以目录域也进入矩阵。
- **模板变体（6 个）**：默认、显式字体、主题属性残留、Body Text 偏差、缺失样式、样式链。变体不落库，由 `src/fidelitygate/benchmark/variants.py` 确定性生成到 `out/style-fidelity/variants/`。
- **探针（24 格）**：Normal / Body Text / First Paragraph / Heading 1~3 / Table Caption / Verbatim Char 的字体、字号、行距，以及 `toc.present`。期望值取自基准模板 `templates/reference.docx` 的样式约定。
- **输出**：`report.json`（完整矩阵、每格的期望/实际/来源、变体预期失败是否一致、pandoc 版本、日期、git commit、样例 sha256、baseline 比较）与 `report.html`（可视化矩阵）。
- **baseline 与阈值**：`benchmarks/style-fidelity/baseline.json` 按 pandoc 版本记录矩阵与通过率；阈值字段为 `max_regressions`、`min_pass_rate`、`required_variants`（默认要求 `default` 与 `explicit-font` 两个变体零失败）。`--check` 在回归数超过 `max_regressions`、通过率低于 `min_pass_rate` 或必需变体出现失败时返回 1。
- **可复现**：样例与契约记录 sha256；变体由代码生成；报告记录 pandoc 实际版本、Python、平台与 commit。

### 新增模板变体

1. 在 `src/fidelitygate/benchmark/variants.py` 的 `VARIANTS` 里加一个 `VariantSpec`（`id` / `title` / `description` / `expected_failures`）。
2. 在同文件加一个 builder `_build_xxx(base, dest)` 并注册到 `BUILDERS`。
3. 用 `--variants default,<新id>` 只跑这两个变体检查；如果 `expected_failures` 与实测不一致，报告里的"预期失败"会显示不一致。
4. 确认是有意改变矩阵后，跑 `--update-baseline` 提交新的 baseline。

### 新增 pandoc 版本

把另一版 pandoc 解压到任意目录，用 `--pandoc <版本标签>=<可执行文件路径>` 传入（可重复）；不传时使用 `PANDOC` 环境变量 / `D:\tools\pandoc\...` / PATH 上的当前版本。只有一个版本时基准照常生成报告并记录实际版本；要比较差异就追加第二版并重跑 `--update-baseline`（`reported_version` 会记录真实版本号）。

### 不覆盖的样式维度

run 级直接格式与字符样式覆盖、页眉/页脚/页码与分节、表格边框/列宽/三线表、自动编号与字段、图片/公式/文本框、渲染后的视觉结果、Word/WPS/LibreOffice 的渲染差异。完整列表在 `report.json` 的 `uncovered_dimensions` 与 [`benchmarks/style-fidelity/README.md`](benchmarks/style-fidelity/README.md)。

### Word COM oracle

`--oracle com` 在 Windows + 已安装 Word 的机器上读取样式级 `Font.Name`、`Font.NameFarEast`、`Font.Size`，与 FidelityGate 的有效值逐项比对；非 Windows / 无 Word 时报告标注 `skipped`，不影响其它结果。它只作开发期交叉验证，CI 不依赖 Word。边界：只比样式级字体/字号，不比行距、run 级直接格式、页眉页脚与渲染结果；中文 Word 的内置样式名与英文别名双查；主题回退差异单独记入 `notes`，不计入 mismatch。

## 工作流

```text
Markdown
  │ check / fix
  ▼
fixed.md ──pandoc + reference.docx──▶ docx
                                      │
                                      ▼
                             verify --explain
                                      │
                         ┌────────────┴────────────┐
                         ▼                         ▼
                   template-check             repair-plan
                         │                         │
                         └────── template-fix ─────┘
                                      │
                                      ▼
                              重新转换 + 复验
```

## 当前限制（明确边界）

- `verify` 已覆盖样式级与 run 级直接格式；run 级字体当前按文本主脚本选择（中文按 `eastAsia`，其余按 `ascii`），超链接内 run、复杂文本框/字段和混合脚本逐字符级检查仍有限制。
- `template-check` 只检查代码中列出的必需样式与主题字体属性；不检查页眉页脚、编号、三线表边框和所有直接格式。
- `repair-plan` 用贪心集合覆盖选动作集，不保证全局最优；成本模型是固定的启发式权重，不含真实工时估计；`source` / `output` 层只给出建议，不生成补丁。
- `template-fix` 只做可解释的模板加固，不创建缺失样式，也不改页面设置。
- `ST-004` 仍是简化的 GB/T 7714 检查，不是完整文献著录解析；需要更强的文献检查可使用 `gbt7714-2025-check`。
- GUI 目前对应的是原有的检查/修复/校验入口；新增诊断命令以 CLI 为主。
- `style-benchmark` 只比较样式级有效值与 TOC 域，不渲染页面；不覆盖 run 级直接格式、页眉页脚、表格边框、编号与字段（完整列表见基准的 `uncovered_dimensions`）。

## 与相关项目的关系

FidelityGate 不试图替代以下项目，而是补充它们没有覆盖的诊断层：

- [pandoc](https://pandoc.org/)：格式转换事实标准；它的 reference.docx 语义是 FidelityGate 的重要输入。
- [md-to-word](https://github.com/ls-open/md-to-word)：确定性 Markdown→DOCX 编译器；其模板反推与门禁思路对本项目有启发。
- [texere](https://github.com/Rayminliu/texere)：模板驱动的渲染/视觉验收流水线。
- [WordFormat](https://github.com/AfishInLake/WordFormat)：成品 Word 的格式检查与修复。
- [limae](https://github.com/Luolc/limae)：严谨的中文 Markdown 排版 linter。
- [pandoc-format-fidelity](https://github.com/markup-carve/pandoc-format-fidelity)：AST 层的格式保真基准；本项目的方向是样式层。

更完整的 2026-12 项目扫描、差异与创新点讨论见 [研究备忘录](research/2026-12-22-相似项目扫描与创新点.md)。

## 开发与测试

```powershell
pytest -q
ruff check src tests scripts
```

当前测试数：92（2026-12-23）。部分测试依赖仓库内的 `templates/reference.docx`；pandoc 集成测试在找不到 pandoc 时自动跳过。

打包 Windows 单文件 exe：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

产物：`dist\FidelityGate.exe`。

## 规则与文档

- [规则清单](docs/规则清单.md)
- [课程过程材料](docs/00-课程要求与评分.md)（包含早期 DocGuard 时期的文档，作为项目历史保留）
- [研究备忘录](research/2026-12-22-相似项目扫描与创新点.md)

## License

MIT。见 [LICENSE](LICENSE)。
