"""Day 2 spike：验证 pandoc -> docx -> python-docx 的样式可读性。

要回答三个问题：
1. pandoc 生成的 docx，python-docx 能否打开并读到段落/样式？
2. 字体是否写在主题（theme）里，导致 font.name 为 None？
3. 用自定义 reference.docx 能否改变输出样式（保真校验的前提）？
"""

import os
import subprocess
import sys
import zipfile
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree

PANDOC = os.environ.get("PANDOC", r"D:\tools\pandoc\pandoc-3.13\pandoc.exe")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "spike" / "out"

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def run(cmd):
    result = subprocess.run(cmd, capture_output=True, check=False)
    if result.returncode != 0:
        print(result.stderr.decode("utf-8", "replace"))
        raise SystemExit(f"命令失败：{' '.join(cmd)}")
    return result.stdout


def theme_fonts(docx_path: Path):
    """读取 docx 主题里的 major/minor 字体。"""
    with zipfile.ZipFile(docx_path) as archive:
        name = "word/theme/theme1.xml"
        if name not in archive.namelist():
            return {}
        root = etree.fromstring(archive.read(name))
    fonts = {}
    for kind in ("majorFont", "minorFont"):
        element = root.find(f".//{{{A_NS}}}{kind}")
        if element is None:
            continue
        latin = element.find(f"{{{A_NS}}}latin")
        east_asian = element.find(f"{{{A_NS}}}ea")
        fonts[kind] = {
            "latin": latin.get("typeface") if latin is not None else None,
            "ea": east_asian.get("typeface") if east_asian is not None else None,
        }
    return fonts


def rfonts_of(style):
    rpr = style.element.find(qn("w:rPr"))
    if rpr is None:
        return {}
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        return {}
    return {key.split("}")[-1]: value for key, value in rfonts.attrib.items()}


def resolve(fonts, key):
    if not key:
        return None
    if key in ("minorHAnsi", "minorAscii", "minorEastAsia"):
        return fonts.get("minorFont", {}).get("latin")
    if key in ("majorHAnsi", "majorAscii", "majorEastAsia"):
        return fonts.get("majorFont", {}).get("latin")
    return key


def report(path: Path, title: str):
    print(f"\n=== {title} ===")
    print(f"文件：{path.name}  大小：{path.stat().st_size} bytes")

    fonts = theme_fonts(path)
    print(f"主题字体：{fonts}")

    doc = Document(str(path))
    print(f"段落数：{len(doc.paragraphs)}  表格数：{len(doc.tables)}")

    counter = counter_styles(doc)
    print(f"段落样式分布：{counter}")

    for style_name in ("Normal", "Body Text", "First Paragraph", "Heading 1"):
        if style_name not in [s.name for s in doc.styles]:
            continue
        style = doc.styles[style_name]
        raw = rfonts_of(style)
        resolved = {k: resolve(fonts, v) for k, v in raw.items()}
        size = style.font.size.pt if style.font.size else None
        spacing = style.paragraph_format.line_spacing
        print(
            f"  [{style_name}] font.name={style.font.name!r} size={size} "
            f"line_spacing={spacing}\n"
            f"      rFonts={raw}\n"
            f"      解析后={resolved}\n"
            f"      有效字体（含继承）={effective_fonts(doc, style, fonts)}"
        )

    print("  前 5 段：")
    for paragraph in doc.paragraphs[:5]:
        text = paragraph.text.strip()
        if text:
            print(f"    {paragraph.style.name:<16} {text[:30]}")
    return doc


def counter_styles(doc):
    from collections import Counter

    return Counter(p.style.name for p in doc.paragraphs if p.text.strip())


def make_reference(path: Path):
    data = run([PANDOC, "--print-default-data-file", "reference.docx"])
    path.write_bytes(data)


def customize_reference(src: Path, dst: Path):
    doc = Document(str(src))

    def hard_set(style, name: str, size_pt: float):
        style.font.name = name
        style.font.size = Pt(size_pt)
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.get_or_add_rFonts()
        rfonts.set(qn("w:eastAsia"), name)
        # 主题字体优先级高于显式字体，必须删掉才能生效
        for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            key = qn(f"w:{attr}")
            if key in rfonts.attrib:
                del rfonts.attrib[key]

    hard_set(doc.styles["Normal"], "宋体", 12)
    hard_set(doc.styles["Heading 1"], "黑体", 16)
    doc.save(str(dst))


def style_chain(style):
    chain = []
    current = style
    while current is not None:
        chain.append(current)
        current = current.base_style
    return chain


def merged_rfonts(style):
    """沿 base_style 链合并 rFonts，子样式覆盖父样式。"""
    merged = {}
    for item in reversed(style_chain(style)):
        merged.update(rfonts_of(item))
    return merged


def doc_default_rfonts(doc):
    root = doc.styles.element
    node = root.find(qn("w:docDefaults"))
    if node is None:
        return {}
    node = node.find(qn("w:rPrDefault"))
    if node is None:
        return {}
    node = node.find(qn("w:rPr"))
    if node is None:
        return {}
    node = node.find(qn("w:rFonts"))
    if node is None:
        return {}
    return {key.split("}")[-1]: value for key, value in node.attrib.items()}


def effective_fonts(doc, style, fonts):
    """样式链 + 文档默认值 + 主题解析后的最终字体。"""
    merged = doc_default_rfonts(doc)
    merged.update(merged_rfonts(style))
    return {k: resolve(fonts, v) for k, v in merged.items()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = ROOT / "examples" / "demo.md"

    default_docx = OUT / "demo_default.docx"
    run([PANDOC, str(source), "-o", str(default_docx)])
    report(default_docx, "pandoc 默认输出")

    reference = OUT / "reference.docx"
    make_reference(reference)
    print(f"\n默认 reference.docx：{reference.stat().st_size} bytes")

    custom = OUT / "reference_custom.docx"
    customize_reference(reference, custom)

    custom_docx = OUT / "demo_custom_ref.docx"
    run([PANDOC, str(source), "--reference-doc", str(custom), "-o", str(custom_docx)])
    doc = report(custom_docx, "套用自定义 reference.docx（宋体 12pt）")

    normal = doc.styles["Normal"]
    size_ok = normal.font.size is not None and abs(normal.font.size.pt - 12) < 0.1
    font_ok = normal.font.name == "宋体"

    heading = doc.styles["Heading 1"]
    heading_rfonts = merged_rfonts(heading)
    heading_ok = heading_rfonts.get("eastAsia") == "黑体"

    print("\n=== 判定 ===")
    print(f"能读出字号：{'是' if normal.font.size else '否'}（{normal.font.size.pt if normal.font.size else '-'}pt）")
    print(f"字号随模板变化：{'是' if size_ok else '否'}")
    print(f"字体名可读且随模板变化：{'是' if font_ok else '否'}（{normal.font.name!r}）")
    print(f"标题字体可被模板控制：{'是' if heading_ok else '否'}（{heading_rfonts.get('eastAsia')!r}）")
    return 0 if (size_ok and font_ok and heading_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
