# style-fidelity 基准

> 模板变体 × 样式探针 × pandoc 版本。测的是“模板的样式契约在输出 docx 里是否真的生效”，
> 而不是“Markdown 内容是否存活”（那是 `pandoc-format-fidelity` 的 AST 层）。

## 一条命令

```powershell
fidelitygate style-benchmark --out out/style-fidelity --oracle com
```

产物（`out/` 不进版本库）：

```text
out/style-fidelity/
├─ report.json           完整矩阵 + 元数据 + baseline 比较
├─ report.html           可视化矩阵（浏览器打开）
├─ variants/             6 个 reference.docx 变体（代码生成）
└─ conversions/<pandoc>/<variant>/<sample>.docx
```

## 矩阵怎么读

- 行 = 模板变体，列 = 探针（`normal.font`、`heading_1.size`、`toc.present` …）。
- 期望值 = `templates/reference.docx` 的样式约定（TOC 固定要求存在）。
- 每个变体在 `src/fidelitygate/benchmark/variants.py` 里声明 `expected_failures`；
  报告会核对“实际失败的探针”是否等于“设计的预期失败”，防止矩阵悄悄漂移。

`pandoc 3.13` 下的基线（3 份样例汇总，每变体 24 个探针）：

| 变体 | pass | fail | 设计意图 |
|---|---|---|---|
| default | 24 | 0 | 仓库模板原样，契约全过 |
| explicit-font | 24 | 0 | 字体从 docDefaults 显式继承，仍全过 |
| theme-residue | 17 | 7 | 去掉显式字体只留主题属性 → 7 个字体探针失败 |
| body-deviation | 23 | 1 | Body Text 11pt → `body_text.size` 失败 |
| missing-style | 6 | 18 | 6 个样式缺失 → 其 font/size/spacing 共 18 个探针失败 |
| style-chain | 23 | 1 | Body Text 继承 10.5pt 基样式 → `body_text.size` 失败 |

合计 117 pass / 27 fail（通过率 0.8125）。具体每格见 `baseline.json`。

## 文件

- `samples/*.md`：3 份样例——`01-body.md`（正文 + 行内代码）、`02-headings.md`（Heading 1~3）、
  `03-blocks.md`（表格 + 题注 + 代码块 + 引用）。转换统一带 `--toc`。
- `baseline.json`：按 pandoc 版本记录的矩阵、通过率与阈值（含样例 sha256）。
- 变体不落库，由代码生成；新增变体改 `src/fidelitygate/benchmark/variants.py`。

## 新增模板变体

1. 在 `src/fidelitygate/benchmark/variants.py` 的 `VARIANTS` 增加一个 `VariantSpec`：
   `id`、`title`、`description`、`expected_failures`（该变体设计上应当失败的探针 id 列表）。
2. 写 builder：`def _build_xxx(base: Path, dest: Path) -> None:`，并用 python-docx / lxml 修改样式；
   注册到 `BUILDERS`。
3. 小范围验证：`fidelitygate style-benchmark --variants default,<新id> --samples 01-body`；
   看报告里的“预期失败”列是否与实际一致。
4. 正式更新：`fidelitygate style-benchmark --update-baseline` 并提交 `baseline.json`。

## 新增 pandoc 版本

基准默认只发现一个 pandoc（`PANDOC` → `D:\tools\pandoc\...` → PATH）。
比较多个版本时显式传入，可重复：

```powershell
fidelitygate style-benchmark `
  --pandoc 3.13="D:\tools\pandoc\pandoc-3.13\pandoc.exe" `
  --pandoc 2.19="C:\tools\pandoc-2.19\pandoc.exe" `
  --update-baseline
```

只有一版时报告照常生成，并把实际版本写入 `report.json` 与 baseline；
`report.json` 的 `notes` 会提醒如何补第二版。版本键是 `--pandoc` 左侧的标签，
`reported_version` 记录 `pandoc --version` 的真实输出。

## baseline 与阈值

`--check` 对“当前 pandoc 版本在 baseline 里有记录”的那些版本做比较：

- `max_regressions`（默认 0）：baseline 为 pass、当前为 fail 的格子数超过它即失败；
- `min_pass_rate`：当前版本的通过率低于它即失败（baseline 首次记录时取当前通过率）；
- `required_variants`（默认 `default`、`explicit-font`）：这些变体必须零失败。

版本不在 baseline 里时只记录为 `new_version`、不判回归；要纳入回归先在目标环境跑一次
`--update-baseline` 并把对应的 baseline 版本提交。

## Word COM oracle

`--oracle com` 会启动本机 Word，逐个打开 `conversions/` 下的 docx，读样式级
`Font.Name`（拉丁）、`Font.NameFarEast`（东亚）、`Font.Size`，与 FidelityGate 的
`StyleResolver` 结果交叉比对。只在 Windows + 已安装 Word 时可用，否则报告里 `status=skipped`。

边界（也写在 `report.json` 的 `oracle.boundaries`）：

- 只比样式级字体/字号，不比行距、run 级直接格式、字符样式、页眉页脚与渲染结果；
- 中文 Word 的内置样式名（如 正文 / 标题 1 / 正文文本 / 题注 / TOC 标题）与英文别名双查；
- Word 把未定义的样式当作内置样式提供时，只记 `notes`，不算 mismatch（存在性不在 oracle 范围）；
- 主题/默认回退导致的字体差异单列在 `notes`，不计入 mismatch；
- CI 不依赖 Word，oracle 是开发期交叉验证。

## 不覆盖的维度

- run 级直接格式与字符样式覆盖；
- 页眉、页脚、页码与分节设置；
- 表格边框、填充、列宽与三线表样式；
- 自动编号、字段、交叉引用与书签；
- 图片、公式、文本框及其题注；
- 渲染后的视觉结果；
- Word / WPS / LibreOffice 的渲染差异。

完整列表见 `report.json` 的 `uncovered_dimensions`。

## CI

`.github/workflows/ci.yml` 的 `style-benchmark` job 在 ubuntu 上安装 pandoc 后运行
`fidelitygate style-benchmark --check` 并上传报告 artifact。CI 的 pandoc 版本若不在 baseline 中，
该 job 只记录新版本、不判回归；要把 CI 环境纳入回归，就在 CI 上生成对应版本的 baseline 条目。

单元测试 `tests/test_benchmark.py` 覆盖：变体生成与契约、6 个变体的“预期失败 = 实际失败”、
矩阵聚合、baseline 回归/阈值、报告落盘、oracle 比较逻辑，以及一个最小的 pandoc 集成测试
（没有 pandoc 时自动跳过）。
