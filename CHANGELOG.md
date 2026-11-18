# Changelog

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
