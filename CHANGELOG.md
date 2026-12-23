# Changelog

> 项目曾用名 **DocGuard**；2026-12-22 起更名为 **FidelityGate**。以下 0.4.x 及更早记录保留历史名称。

## 未发布

### Added

- Closes #12
- 新增 `style-benchmark` 命令：6 个 reference.docx 变体（默认 / 显式字体 / 主题属性残留 / Body Text 偏差 / 缺失样式 / 样式链）× 3 份 Markdown 样例 × 可配置 pandoc 版本的样式保真基准；
  - 24 个探针（Normal、Body Text、First Paragraph、Heading 1~3、Table Caption、Verbatim Char 的字体/字号/行距 + 目录域），期望值取自 `templates/reference.docx` 的样式契约；
  - 输出 `report.json` 与 `report.html`，记录 pandoc 版本、日期、git commit、样例 sha256、每个单元格的期望/实际/来源与未覆盖维度；
  - baseline 与阈值：`benchmarks/style-fidelity/baseline.json`（按 pandoc 版本分组）、`--check` / `--update-baseline`、`max_regressions` / `min_pass_rate` / `required_variants`；
  - `--pandoc VERSION=PATH` 可重复指定多版本 pandoc；只有一个版本时仍记录实际版本号；
  - `--oracle com` 用 Word COM 交叉验证样式级字体/字号（Windows + Word 可用时，否则 skipped），边界写入报告。
- 新增 `benchmarks/style-fidelity/`（样例、baseline 与说明）与独立脚本 `scripts/style_fidelity_benchmark.py`；
- CI 新增 `style-benchmark` job（安装 pandoc 后运行 `--check` 并上传报告 artifact）。

### Changed

- `repair-plan` v2：从“同源合并”升级为**候选动作 + 确定性贪心集合覆盖**（#11）；
  - 新增 `source`（源 Markdown）与 `output`（成品兜底）层候选，与原有 `reference_template` / `conversion` 并列；
  - 引入成本模型：`conversion` / `reference_template` = 1，`source` = 2 + 每处 1，`output` = 4 + 每处 1，主题动作额外 +2；
  - 一个动作可以覆盖多个根因组（同一主题属性下的多个正文样式），计划动作数少于逐组处理；
  - JSON 新增 `findings`、`covered_findings`、`uncovered_findings`、`total_cost`、`candidates_evaluated`、`cost_model`，动作新增 `cost` 与 `covered_findings`；原有字段全部保留。
- 根因组的分组键不再包含 `theme_attr` 与 `source_kind`：同一目标上“主题残留”与“显式错值”合并为一个动作。

### Verified

- 新增 6 个测试：主题动作跨组覆盖、成本不足时不选主题动作、Finding 全覆盖且不重复、计划确定性、旧字段兼容、成本模型分层结果
- 新增 21 个测试（style-fidelity）：6 个变体的预期失败 = 实际失败、契约提取、矩阵聚合、baseline 回归/阈值、报告落盘、oracle 比较与最小 pandoc 集成测试
- 本地 pandoc 3.13：6 变体 × 24 探针 × 3 样例 = 144 格，117 pass / 27 fail（通过率 0.8125）；6 个变体的预期失败与实际失败全部一致
- Word COM oracle（本机 Word）：18 个 docx，字体/字号 342 项匹配、0 项不一致；样式存在性差异记入 notes
- 测试：92 passed；`ruff check src tests scripts` 通过

## 0.6.0 — 2026-12-22

### Added

- Closes #10
- `CV-006`：检测 run 级直接字体/字号覆盖，以及字符样式带来的局部覆盖；
- `ValueSource.level`：区分 `doc_defaults` / `paragraph` / `character` / `run` 来源；
- `StyleResolver` 增加字符样式链、run 级字体和 run 级字号解析；
- `verify --explain`/`--json` 输出 CV-006 的段落数、run 数、来源与文本样例；
- `repair-plan` 将 run 级直接覆盖归为 `output` 层动作，与模板层动作分开。

### Verified

- 新增 run 级字体、run 级字号、字符样式、合规直接格式、无重复报告等测试
- 测试：65 passed；`ruff check src tests scripts` 通过

### Known limitations

- run 级字体按文本主脚本选择（中文 → `eastAsia`，其他 → `ascii`）；
- 超链接内 run、复杂文本框/字段、逐字符混合脚本尚未覆盖；
- CV-006 只报告，不自动移除 Word 直接格式。

## 0.5.0 — 2026-12-22

### Changed

- 项目更名为 **FidelityGate**：包名 `fidelitygate`、CLI `fidelitygate`、入口模块 `fidelitygate.cli`
- 仓库准备改为公开；主叙事从“又一个质量门禁”收窄为“Markdown→DOCX 保真归因与最小修复”

### Added

- `verify --explain`：每个保真问题带 `cause` / `evidence` / `action`，并记录有效值来源（`docDefaults` / `style` / `theme`）
- `verify` 将同源、同值、同属性的段落问题合并为 Finding，并统计受影响段落数
- `repair-plan`：把 Findings 压缩为最小修复动作，输出 `root_causes` 与 `actions`
- `template-check`：TPL-001~004，检查主题字体残留、正文样式族不一致、必需样式缺失、继承循环
- `template-fix`：备份后加固 reference.docx，物化主题字体、统一正文样式；可配合 `--apply`
- `tests/test_fidelity.py`：归因、根因压缩、模板体检与模板加固测试

### Verified

- 测试：59 passed
- `ruff check src tests scripts`：通过

## 0.4.1 — 2026-11-18

### Fixed

- pandoc 定位改为三级兜底：`PANDOC` 环境变量 → `D:\tools\pandoc` 默认路径 → `PATH`
- 打包后的 exe 支持 `--selftest`：自动验证 check / fix / 模板 / pandoc / verify 全链路

### Verified

- 本机 exe 自检：check 6 个问题、fix 4 处、预览 10.6 KB、verify 0 问题

## 0.4.0 — 2026-11-18

### Added

- 单文件 Windows 可执行程序：`scripts/build_exe.ps1`（PyInstaller onefile + windowed）
- `packaging/entry.py`：打包入口
- GUI 区分资源目录（`APP_ROOT`）与输出目录（`WORK_DIR`），适配 onefile 临时解压

### Notes

- **不打包 pandoc**：`check` / `fix` / `verify` 不依赖它；只有"生成 Word 预览"需要本机有 pandoc
- 产物约 12–15 MB，双击运行，不需要安装 Python

## 0.3.0 — 2026-11-18

### Added

- `docguard gui`：Tkinter 简易界面，选文件 → 检查 / 修复 / 校验
- `run_gui.bat`：双击启动（优先用 `pythonw`，不弹黑框）
- `report.py`：CLI 与 GUI 共用的结果格式化
- 测试：GUI 结果格式化、版本号

### Notes

- 界面只是薄壳，核心逻辑仍在 `engine` / `fix` / `verify`，没有第二套规则
- 不引入 Web、Electron、C#；后续可用 PyInstaller 打包成 exe

## 0.2.0 — 2026-11-18

规则集补全，初版功能冻结。

### Added

- `check`：15 条规则
  - ZH-001~005：中英文空格、全半角标点、中文引号、行尾空格、标题空行
  - ST-001~005：标题层级、图表编号、图表引用、参考文献、摘要/关键词
  - CV-001~005：字体、字号、行距、一级标题、目录
- `fix`：L1 五条规则全部支持自动修复
  - 生成 `fixed.md`、`changes.json`、`diff.html`、`fixed.docx`
  - 幂等性测试
- `verify`：docx 样式解析
  - 主题字体 + `baseStyle` 继承 + `docDefaults` 优先级
  - 跳过行内代码（`Verbatim` 字符样式）
- 语料库骨架：`examples/corpus/`、标注模板、`scripts/corpus_report.py`
- `templates/reference.docx` 团队模板
- CI：Python 3.11 / 3.12 跑 ruff + pytest

### Changed

- `requires-python` 提升到 `>=3.10`
- 规则解析统一走 `mask_code`，跳过代码块、行内代码与 URL

### Known limitations

- `verify` 只解析样式级，run 级直接格式与字符样式未覆盖
- `fix` 只处理 L1
- ST-004 只检查章节、编号、类型标识、年份与引用对应，不做完整 GB/T 7714 解析

## 0.1.0 — 2026-11-04

- 项目骨架、`check` 四规则、测试与示例
