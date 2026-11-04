# Day 2 Spike 结论：pandoc → docx 样式可读性

- **日期**：2026-11-04
- **环境**：Python 3.11.9 / pandoc 3.13（便携版）/ python-docx 1.2.0 / Word（COM 作为判定基准）
- **脚本**：`spike/day2_docx.py`

## 目标

验证"转换保真校验"是否可行：能否读出 pandoc 输出 docx 的字体、字号、行距，并与模板比对。

## 结果

| 检查项 | pandoc 默认输出 | 套自定义 reference.docx | 结论 |
|---|---|---|---|
| 打开、段落、样式 | 6 段；Heading 1/2、First Paragraph、Body Text | 同 | ✅ 可读 |
| Normal 字体 | `font.name=None`，rFonts 为空，实际来自主题 Aptos | 宋体 12pt（显式） | ⚠️ 必须解析主题 |
| Heading 1 | 主题 `majorHAnsi` → Aptos Display | 黑体 16pt（显式） | ✅ 可被模板控制 |
| Heading 2 | 主题 `+中文标题` → 等线 Light | 未改，仍是主题 | ⚠️ 需逐个标题级别处理 |
| Body Text | 11pt（独立于 Normal） | 仍是 11pt | ⚠️ 有独立字号，不能只看 Normal |
| Word 实测 | — | 标题 1 = 黑体 16，正文 = 宋体 12 | ✅ 显式字体优先于 docDefaults 的主题 |

## 三个关键发现

### 1. 字体可能写在主题里，`font.name` 是 `None`

pandoc 默认 reference 的 `docDefaults`：

```xml
<w:rFonts w:asciiTheme="minorHAnsi" w:eastAsiaTheme="minorEastAsia"
          w:hAnsiTheme="minorHAnsi" w:cstheme="minorBidi"/>
```

python-docx 读 `style.font.name` 得到 `None`。**只读 `font.name` 会把"主题字体"误判成"没设置字体"。**

### 2. 显式字体优先，但解析时必须显式实现这个优先级

Word 实测：Heading 1 的样式里同时存在显式 `ascii="黑体"` 和继承自 docDefaults 的 `asciiTheme="minorHAnsi"`，最终渲染为黑体。说明**显式属性覆盖主题属性**。

但 python-docx 的样式链合并是属性级合并，两者会同时留在结果里。解析器必须按"显式 > 主题 > 默认"的优先级取值，否则会解析成 Aptos。

### 3. pandoc 的正文不是 Normal，是 Body Text

段落样式分布：

```
Counter({'Heading 2': 2, 'First Paragraph': 2, 'Heading 1': 1, 'Body Text': 1})
```

`Body Text` 自带 11pt，覆盖了 Normal 的 12pt。**校验必须按"段落实际样式链"解析**，不能只检查 Normal 样式。

## 对 `verify` 的影响

需要实现：

| 能力 | 说明 |
|---|---|
| 主题字体解析 | 读 `word/theme/theme1.xml` 的 major/minor latin、ea |
| 样式继承链 | 段落样式 → baseStyle 链 → docDefaults |
| 优先级规则 | 显式 ascii/hAnsi/eastAsia > 对应主题属性 > 文档默认 |
| 覆盖 pandoc 样式集 | Normal、Body Text、First Paragraph、Heading 1–6、Caption |
| 行距 | `paragraph_format.line_spacing`，同样要沿链继承 |

## 判定

**通过（有条件）**：技术可行，但比"读 font.name"复杂一个量级。`verify` 的工作量按 1 周估（对应 Issue 5）。

## 复现

```powershell
$env:PANDOC = "D:\tools\pandoc\pandoc-3.13\pandoc.exe"
.\.venv\Scripts\python.exe spike\day2_docx.py
```

输出在 `spike/out/`：

- `demo_default.docx`：pandoc 默认输出
- `reference.docx` / `reference_custom.docx`：默认与自定义模板
- `demo_custom_ref.docx`：套用自定义模板的输出

## 下一步

1. 把解析逻辑抽成 `src/docguard/docx/style.py`（主题 + 继承 + 优先级）。
2. `verify` 实现 5 项检查：字体、字号、行距、标题样式、目录。
3. Word COM 只作为开发期的判定 oracle，CI 不依赖 Word。
