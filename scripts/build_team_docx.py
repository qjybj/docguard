"""生成《FidelityGate 立项说明与团队分工》docx。"""

import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

OUT = r"D:\Projects\oss-course\docs\02-计划\FidelityGate-立项与分工.docx"

NAVY = RGBColor(0x1F, 0x38, 0x64)
GRAY = RGBColor(0x59, 0x59, 0x59)
HEAD_FILL = "1F3864"
ALT_FILL = "F2F5FA"
CODE_FILL = "F4F4F4"
CALLOUT_FILL = "EAF1FB"


def set_east_asia(obj, name):
    rpr = obj._element.get_or_add_rPr() if hasattr(obj, "_element") else obj.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)


PPR_AFTER_PBDR = (
    "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
    "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN",
    "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
    "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
    "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl",
    "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange",
)
PPR_AFTER_SHD = PPR_AFTER_PBDR[1:]

TCPR_AFTER_BORDERS = (
    "w:shd", "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText",
    "w:vAlign", "w:hideMark", "w:headers", "w:cellIns", "w:cellDel",
    "w:cellMerge", "w:tcPrChange",
)
TCPR_AFTER_SHD = TCPR_AFTER_BORDERS[1:]


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.insert_element_before(shd, *TCPR_AFTER_SHD)


def para_shade(p, fill):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.insert_element_before(shd, *PPR_AFTER_SHD)


def bottom_border(p, color="BFBFBF", sz="6"):
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color)
    pBdr.append(bottom)
    pPr.insert_element_before(pBdr, *PPR_AFTER_PBDR)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)


def no_split(row):
    trPr = row._tr.get_or_add_trPr()
    cantSplit = OxmlElement("w:cantSplit")
    trPr.append(cantSplit)


def cell_text(cell, text, size=9, bold=False, color=None, align=None):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.15
    if align is not None:
        p.alignment = align
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = "微软雅黑"
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "微软雅黑")
    if color is not None:
        run.font.color.rgb = color


def add_table(doc, headers, rows, widths, sizes=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    hdr = table.rows[0]
    no_split(hdr)
    repeat_header(hdr)
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.width = Cm(widths[i])
        shade(c, HEAD_FILL)
        cell_text(c, h, size=9, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF),
                  align=WD_ALIGN_PARAGRAPH.CENTER)
    for r_idx, row in enumerate(rows):
        cells = table.add_row().cells
        no_split(table.rows[-1])
        for i, val in enumerate(row):
            cells[i].width = Cm(widths[i])
            if r_idx % 2 == 1:
                shade(cells[i], ALT_FILL)
            size = 9 if sizes is None else sizes[i]
            cell_text(cells[i], val, size=size)
    return table


def add_bullets(doc, items):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.4
        r = p.add_run(it)
        r.font.size = Pt(10.5)
        r.font.name = "宋体"
        r._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")


def add_body(doc, text, size=10.5, bold=False, color=None, space_after=4):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(text)
    r.bold = bold
    r.font.size = Pt(size)
    r.font.name = "宋体"
    r._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")
    if color is not None:
        r.font.color.rgb = color
    return p


def add_code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.3)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.1
    para_shade(p, CODE_FILL)
    r = p.add_run(text)
    r.font.size = Pt(9)
    r.font.name = "Consolas"
    r._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Consolas")


def add_callout(doc, text):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    cell = table.rows[0].cells[0]
    cell.width = Cm(16.6)
    cell.text = ""
    # 左边框（必须在 shd 之前，保证 tcPr 子元素顺序）
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "18")
    left.set(qn("w:space"), "0")
    left.set(qn("w:color"), "2E5C9A")
    borders.append(left)
    tcPr.insert_element_before(borders, *TCPR_AFTER_BORDERS)
    shade(cell, CALLOUT_FILL)
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.4
    r = p.add_run(text)
    r.font.size = Pt(11)
    r.font.name = "微软雅黑"
    r._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "微软雅黑")


def add_page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("FidelityGate 立项说明 v0.1 · 第 ")
    r1.font.size = Pt(8)
    r1.font.color.rgb = GRAY
    r1.font.name = "微软雅黑"

    run = p.add_run()
    run.font.size = Pt(8)
    run.font.color.rgb = GRAY

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)

    r2 = p.add_run(" 页")
    r2.font.size = Pt(8)
    r2.font.color.rgb = GRAY
    r2.font.name = "微软雅黑"


def main():
    doc = Document()

    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "宋体"
    normal.font.size = Pt(10.5)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")

    h1 = styles["Heading 1"]
    h1.font.name = "微软雅黑"
    h1.font.size = Pt(15)
    h1.font.bold = True
    h1.font.color.rgb = NAVY
    h1.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "微软雅黑")
    h1.paragraph_format.space_before = Pt(16)
    h1.paragraph_format.space_after = Pt(6)

    title = doc.add_paragraph()
    title.paragraph_format.space_after = Pt(2)
    tr = title.add_run("FidelityGate 立项说明与团队分工")
    tr.bold = True
    tr.font.size = Pt(22)
    tr.font.name = "微软雅黑"
    tr.font.color.rgb = NAVY
    tr._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "微软雅黑")

    meta = doc.add_paragraph()
    meta.paragraph_format.space_after = Pt(14)
    mr = meta.add_run("版本 v0.1 ｜ 2026-11-04 ｜ 用途：团队同步与分工讨论")
    mr.font.size = Pt(9)
    mr.font.color.rgb = GRAY
    mr.font.name = "微软雅黑"
    mr._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "微软雅黑")
    bottom_border(meta)

    doc.add_heading("一、一句话", level=1)
    add_callout(
        doc,
        "FidelityGate 是一个中文课程文档的质量门禁：检查 Markdown 规范 → 转成 docx → "
        "校验转换后的样式保真 → 输出报告。目标不是再做一个编辑器，而是补上通用工具"
        "（markdownlint / pandoc）不管的那一段。",
    )

    doc.add_heading("二、为什么选这个方向", level=1)
    add_bullets(doc, [
        "课程硬要求：5 人，每人至少 1 个知名项目的 merged PR；“知名”= 领域内几百星即可。",
        "团队技能匹配：C++ / Java / Python。工具用 Python 写，三种语言都能在上下游找到对应项目。",
        "上游池足够大：8 个项目，覆盖 Python、Java、C，PR 不会全挤在一个仓库。",
        "每天用得上：课程报告、论文都走 Markdown → docx，自己就是用户。",
    ])

    doc.add_heading("三、要解决的三个问题", level=1)
    add_table(
        doc,
        ["#", "问题", "为什么痛", "我们怎么做", "验收标准"],
        [
            ["1", "中文排版不规范",
             "中英文之间没空格、全角半角标点混用、中文引号写成英文引号；markdownlint 只面向英文",
             "规则引擎：空格、标点、引号、数字单位，支持自动修复",
             "20 份真实文档，检出与人工标注一致 ≥90%"],
            ["2", "学术结构缺失",
             "图表公式编号不连续、正文引用对不上、参考文献格式不统一",
             "结构规则：编号连续性、引用存在性、GB/T 7714、标题层级",
             "构造 15 个错误样例，全部检出"],
            ["3", "转换保真无法验证",
             "pandoc 转 docx 后字体/字号/行距/目录和模板不一致，只能肉眼发现",
             "用 python-docx 解析产物，与模板逐项比对并报告差异",
             "10 类样式偏差检出 ≥90%，误报 ≤10%"],
        ],
        widths=[0.8, 2.6, 4.8, 5.2, 3.2],
        sizes=[9, 9, 9, 9, 9],
    )
    add_body(doc, "三个问题分别落在输入、结构、输出三个环节，不是同一件事的三种说法。", size=9.5, color=GRAY, space_after=6)

    doc.add_heading("四、MVP 边界（2026-12-31 前）", level=1)
    add_body(doc, "做：", bold=True, space_after=2)
    add_bullets(doc, [
        "check：4 类规则（中文标点、标题层级、图表编号、参考文献）",
        "convert：调用 pandoc，支持 reference.docx 模板",
        "verify：字体、字号、行距、标题样式、目录 5 项",
        "report：HTML 报告（问题 + 行号 + 修复建议）",
        "配置文件 fidelitygate.yml",
        "--fix：只修空格与标点（低风险）",
    ])
    add_body(doc, "不做（写进 README）：", bold=True, space_after=2)
    add_bullets(doc, [
        "OCR",
        "图形界面（二期最多做本地 HTML 预览）",
        "云端服务 / 账号体系",
        "docx → md 反向转换",
        "打包 pandoc（GPL-2.0，分发有义务）",
    ])

    doc.add_heading("五、技术架构", level=1)
    add_code(
        doc,
        "fidelitygate/\n"
        "├─ cli.py          check / convert / verify / report\n"
        "├─ parser/         Markdown → AST（markdown-it-py）\n"
        "├─ rules/          规则引擎（YAML 配置）\n"
        "├─ convert/        pandoc 封装 + reference.docx\n"
        "├─ verify/         docx 保真校验（python-docx）\n"
        "├─ report/         HTML / JSON / 终端\n"
        "└─ templates/      报告模板、规则预设",
    )
    add_body(doc, "技术栈：Python 3.11+、markdown-it-py、python-docx、typer、Jinja2、pandoc（外部命令）。", space_after=2)
    add_body(doc, "不用：C# / Avalonia、Node、Haskell。", space_after=6)

    doc.add_heading("六、分工建议（5 人）", level=1)
    add_table(
        doc,
        ["成员", "角色", "负责模块", "上游仓库", "第一个任务"],
        [
            ["A", "规则引擎", "parser + rules/zh_punct", "Python-Markdown（4.3k）", "3 天 spike：解析 + 1 条规则"],
            ["B", "结构规则", "rules/structure + reference", "markdown-it-py（1.4k）", "标题层级 + 图表编号规则"],
            ["C", "转换与保真", "convert + verify", "commonmark-java（2.7k）", "pandoc 封装 + docx 读取"],
            ["D", "CLI 与报告", "cli + report + 打包", "cmark（2.0k）", "CLI 骨架 + HTML 报告"],
            ["E", "质量与协调", "测试 + 文档 + 上游协调", "mdformat（829）", "测试用例 + README"],
        ],
        widths=[1.4, 2.2, 3.8, 4.6, 4.6],
        sizes=[9, 9, 9, 9, 9],
    )
    add_body(doc, "角色可按实际能力互换；每个人同时负责一个上游 PR。", size=9.5, color=GRAY, space_after=6)

    doc.add_heading("七、时间线（到 1 月）", level=1)
    add_table(
        doc,
        ["周", "日期", "目标"],
        [
            ["W1", "11/04–11/10", "3 天 spike 跑通，立项确认"],
            ["W2", "11/11–11/17", "规则引擎 + 中文标点 5 条"],
            ["W3", "11/18–11/24", "结构规则 3 类"],
            ["W4", "11/25–12/01", "pandoc 转换 + 模板"],
            ["W5", "12/02–12/08", "docx 保真校验 5 项"],
            ["W6", "12/09–12/15", "HTML 报告 + 配置 + fix"],
            ["W7", "12/16–12/22", "测试、示例、README、打包"],
            ["W8", "12/23–12/31", "汇报 PPT、录屏、复盘"],
        ],
        widths=[1.6, 3.2, 11.8],
        sizes=[9, 9, 9],
    )

    doc.add_heading("八、协作约定", level=1)
    add_bullets(doc, [
        "仓库：D:\\Projects\\oss-course（本地已初始化，远端待建）",
        "分支：feat/<模块>、fix/<问题>；main 保护，PR 合并",
        "提交：type(scope): 描述，如 feat(rules): 增加全角标点规则",
        "接口先定：W2 前冻结 CLI 参数与报告 JSON schema，避免各写各的",
        "同步节奏：每周一 30 分钟，过 PR 状态与阻塞",
    ])

    doc.add_heading("九、风险与应对", level=1)
    add_table(
        doc,
        ["风险", "应对"],
        [
            ["python-docx 读不出关键样式", "Day 2 验证；不行就砍掉保真校验，退化为纯规则检查"],
            ["中文规则误报", "代码块跳过 + 白名单"],
            ["5 人接口不一致", "W2 前冻结 CLI 与 JSON schema"],
            ["AI 生成代码质量", "每个模块必须有测试，PR 前跑 lint + 测试"],
            ["PR 评审慢", "每人备 2 个候选 issue，不押注单个"],
        ],
        widths=[6.6, 10.0],
        sizes=[9, 9],
    )

    doc.add_heading("十、本周就要做的事", level=1)
    for item in [
        "组内确认方向与分工",
        "3 天 spike（A 负责，其他人旁听）",
        "每人认领上游仓库，fork + 读 CONTRIBUTING",
        "建群，定周一同步时间",
        "确定 GitHub 账号与提交邮箱（贡献要记到名下）",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.4
        r = p.add_run("☐  " + item)
        r.font.size = Pt(10.5)
        r.font.name = "宋体"
        r._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")

    doc.add_heading("附：上游项目清单", level=1)
    add_table(
        doc,
        ["上游", "星标", "语言", "最近提交", "适合的 PR"],
        [
            ["Python-Markdown", "4.3k", "Python", "上周", "文档、测试、小 bug"],
            ["commonmark-java", "2.7k", "Java", "上周日", "bug、测试、文档"],
            ["flexmark-java", "2.6k", "Java", "—", "插件、文档"],
            ["cmark", "2.0k", "C", "—", "测试、文档、边界 bug"],
            ["markdown-it-py", "1.4k", "Python", "9 月", "插件示例、文档"],
            ["mdformat", "829", "Python", "—", "插件、规则"],
            ["markdownlint", "6.4k", "JS", "当天", "文档、测试"],
            ["pandoc", "46.8k", "Haskell", "当天", "文档、示例"],
        ],
        widths=[4.2, 1.6, 2.0, 2.4, 6.4],
        sizes=[9, 9, 9, 9, 9],
    )

    add_page_number_footer(section)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc.save(OUT)
    print("saved:", OUT)


if __name__ == "__main__":
    main()
