"""生成《FidelityGate 到底是干啥的？》通俗版 docx。"""

import os

from docx import Document
from docx.shared import Pt
from docx_style import (
    NAVY,
    add_body,
    add_box,
    add_bullets,
    add_code,
    add_page_number_footer,
    add_table,
    add_title,
    set_run_font,
    setup_document,
)

OUT = r"D:\Projects\oss-course\docs\02-计划\FidelityGate-通俗说明.docx"


def main():
    doc = Document()
    section = setup_document(doc, body_size=11)
    add_title(doc, "FidelityGate 到底是干啥的？",
              "给组员看的大白话版 ｜ 2026-11-04 ｜ 5 分钟看完")

    doc.add_heading("先看一个你肯定遇到过的场景", level=1)
    add_box(doc, "周三要交课程报告，你刚经历完：", [
        "用 Markdown 写了 3000 字，pandoc 一转 Word，格式全乱了",
        "“使用Python开发”——中英文挤在一起，模板要求中间有空格",
        "引号是英文的 \"...\"，老师要的是中文引号",
        "图 1、图 2、图 4——图 3 呢？正文还写着“见图 5”，可你只放了 4 张图",
        "转出来的正文是 Calibri，学校要求宋体小四、1.5 倍行距",
        "目录是空的，因为忘了加 --toc",
    ], width_cm=16.0)
    add_body(doc, "你只能一页页翻着改，改完还不确定漏没漏。", space_after=4)
    add_body(doc, "FidelityGate 就是干这个的：交作业之前，帮你把这些坑扫一遍。", bold=True)

    doc.add_heading("它只做三件事", level=1)
    steps = [
        (
            "1. 检查你写的内容",
            (
                "中文标点用对没、中英文之间有没有空格、标题层级有没有跳、图表编号连不连续、"
                "参考文献格式对不对。"
            ),
        ),
        ("2. 帮你转成 Word", "调用 pandoc，套上学校模板，一次转好，不用记命令、不用查参数。"),
        (
            "3. 转完再检查一遍",
            (
                "打开生成的 Word，看字体、字号、行距、标题样式、目录对不对，"
                "和模板不一样就告诉你。"
            ),
        ),
    ]
    for head, desc in steps:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(head)
        set_run_font(r, "微软雅黑", 11.5, bold=True, color=NAVY)
        add_body(doc, desc, space_after=6)
    add_body(doc, "最后给你一份报告：第几行、什么问题、建议怎么改。", bold=True)

    doc.add_heading("它具体能查出什么", level=1)
    add_table(
        doc,
        ["你写的", "它说什么"],
        [
            ["使用Python开发", "第 12 行：中英文之间建议加空格 → 使用 Python 开发"],
            ["他说\"好的\"", "第 8 行：中文内容里用了英文引号，建议改成中文引号"],
            ["## 一级标题 下面直接 #### 三级标题", "第 30 行：标题层级从 2 跳到 4，建议改成 ###"],
            ["见图 5（全文只有 4 张图）", "第 55 行：图 5 不存在，请检查编号"],
            ["转出的 Word 正文是 Calibri", "第 1 页：正文字体应为宋体，当前是 Calibri"],
        ],
        widths=[7.0, 9.0],
        size=9.5,
    )

    doc.add_heading("怎么用", level=1)
    add_code(doc, "fidelitygate check 我的报告.md      # 先检查 Markdown\n"
                  "fidelitygate convert 我的报告.md    # 转成 Word（自动套模板）\n"
                  "fidelitygate verify 我的报告.docx   # 检查 Word 格式")
    add_body(doc, "也可以一条命令全跑：")
    add_code(doc, "fidelitygate all 我的报告.md")
    add_body(doc, "跑完打开 report.html，左边是问题列表，右边是预览，点一条跳一行。")

    doc.add_heading("它不是什么", level=1)
    add_bullets(doc, [
        "不是编辑器：你还在 VS Code、Typora、Obsidian 里写，它不抢你的编辑器",
        "不是 Word 替代品：最后交的还是 docx",
        "不是 AI 写作：不帮你写内容，只检查格式",
        "不是万能的：只管格式和结构，不管你的实验数据对不对",
    ])

    doc.add_heading("那为什么不用现成的？", level=1)
    add_table(
        doc,
        ["现成工具", "它管什么", "它不管什么"],
        [
            ["markdownlint", "英文 Markdown 语法", "中文标点、中文空格、学术编号"],
            ["pandoc", "格式转换", "转完字体对不对、目录全不全"],
            ["Word 拼写检查", "错别字", "Markdown、编号、模板"],
            ["查重系统", "重复率", "格式"],
        ],
        widths=[3.6, 5.2, 7.2],
        size=9.5,
    )
    add_body(doc, "现在的工具是“各管一段”，中间那段没人管。"
                  "FidelityGate 就是把“写 → 查 → 转 → 再查 → 交”串起来。", space_after=4)

    doc.add_heading("每个人具体干什么（大白话）", level=1)
    add_table(
        doc,
        ["谁", "负责", "说白了就是", "做完能看见"],
        [
            ["A", "读 Markdown、找问题", "给文章做体检", "能打印出“第几行有什么问题”"],
            ["B", "定规则、写检查项", "定“什么算错”", "能查出中文标点、编号、参考文献的错"],
            ["C", "转 Word、检查 Word", "管出厂质检", "转出来的 docx 能自动比对模板"],
            ["D", "命令行、报告页面", "做外壳和体检报告", "一条命令跑完，出一个网页报告"],
            ["E", "测试、文档", "挑刺 + 写说明书", "别人照文档能装上、能跑通"],
        ],
        widths=[1.2, 3.8, 5.0, 6.0],
        size=9.5,
    )

    doc.add_heading("八周做出什么", level=1)
    add_table(
        doc,
        ["时间", "能看到什么"],
        [
            ["第 1 周", "能检查 1 条规则（比如中英文空格）"],
            ["第 4 周", "能把 md 转成 Word"],
            ["第 6 周", "能检查 Word 的字体、字号、目录"],
            ["第 8 周", "完整演示：一份有问题的报告 → 检查 → 修复 → 转 Word → 再检查"],
        ],
        widths=[3.2, 12.8],
        size=9.5,
    )

    doc.add_heading("现在每个人要做的事", level=1)
    for i, item in enumerate([
        "装 Python 3.11（不会的找 A）",
        "翻一份自己以前写的课程报告（.md 或 .docx 都行）",
        "周三前跑一次 spike，看看能不能读出 Word 的字体",
        "想一下：你平时写报告，最烦的格式问题是什么？——这就是我们的规则来源",
    ], 1):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.5
        r = p.add_run(f"{i}. {item}")
        set_run_font(r, "宋体", 11)

    doc.add_heading("常见问题", level=1)
    qa = [
        ("我不会 Python，能做吗？",
         "每个人只改自己那一小块，AI 辅助写，写完互相看。真正难的是“想清楚要查什么”，不是写代码。"),
        ("这项目会不会太大？",
         "8 周只做 4 类检查 + 转换 + 检查 Word。做不完就砍，先保证能演示。"),
        ("跟查重有关系吗？",
         "没有。查重管内容重复，我们管格式。"),
        ("为什么不做 Word 插件？",
         "因为大家是先写 Markdown 再转 Word，问题出在转换前后，不在 Word 里面。"),
    ]
    for q, a in qa:
        pq = doc.add_paragraph()
        pq.paragraph_format.space_before = Pt(6)
        pq.paragraph_format.space_after = Pt(1)
        rq = pq.add_run("Q：" + q)
        set_run_font(rq, "微软雅黑", 10.5, bold=True, color=NAVY)
        pa = doc.add_paragraph()
        pa.paragraph_format.space_after = Pt(4)
        pa.paragraph_format.line_spacing = 1.5
        ra = pa.add_run("A：" + a)
        set_run_font(ra, "宋体", 10.5)

    add_page_number_footer(section, "FidelityGate 通俗说明")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc.save(OUT)
    print("saved:", OUT)


if __name__ == "__main__":
    main()
