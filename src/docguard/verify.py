"""docx 保真校验：把产物和模板期望逐项比对。"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path

from docx.oxml.ns import qn
from lxml import etree

from .docx_style import open_docx
from .model import Issue

BODY_STYLES = {"Normal", "Body Text", "First Paragraph", "Body Text Indent"}
HEADING1_STYLES = {"Heading 1"}


@dataclass
class Expectation:
    body_font: str = "宋体"
    body_size: float = 12.0
    line_spacing: float | None = 1.5
    heading1_font: str = "黑体"
    heading1_size: float = 16.0
    require_toc: bool = True


def _has_toc(path: Path) -> bool:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml")
    root = etree.fromstring(xml)
    for element in root.iter(qn("w:instrText")):
        if "TOC" in (element.text or ""):
            return True
    for element in root.iter(qn("w:fldSimple")):
        if "TOC" in (element.get(qn("w:instr")) or ""):
            return True
    return False


def _index_of(doc, paragraph) -> int:
    for index, item in enumerate(doc.paragraphs, start=1):
        if item._p is paragraph._p:
            return index
    return 1


def _body_font(fonts: dict) -> str | None:
    return fonts.get("eastAsia") or fonts.get("ascii")


def _is_code_paragraph(paragraph) -> bool:
    """含 Verbatim 字符样式的段落是行内代码，不按正文校验。"""
    for run in paragraph.runs:
        rpr = run._element.find(qn("w:rPr"))
        if rpr is None:
            continue
        rstyle = rpr.find(qn("w:rStyle"))
        if rstyle is not None and "Verbatim" in (rstyle.get(qn("w:val")) or ""):
            return True
    return False


def verify_docx(path: Path, expect: Expectation | None = None) -> list:
    expect = expect or Expectation()
    doc, resolver = open_docx(path)
    issues = []

    body = [
        p
        for p in doc.paragraphs
        if p.text.strip() and p.style.name in BODY_STYLES and not _is_code_paragraph(p)
    ]

    for paragraph in body:
        got = _body_font(resolver.fonts(paragraph.style))
        if got != expect.body_font:
            issues.append(
                Issue(
                    rule="CV-001",
                    line=_index_of(doc, paragraph),
                    column=1,
                    message=f"第 {_index_of(doc, paragraph)} 段：正文字体应为 {expect.body_font}，实际为 {got or '未设置'}",
                )
            )
            break

    for paragraph in body:
        size = resolver.size(paragraph.style)
        if size is None or abs(size - expect.body_size) > 0.1:
            issues.append(
                Issue(
                    rule="CV-002",
                    line=_index_of(doc, paragraph),
                    column=1,
                    message=f"第 {_index_of(doc, paragraph)} 段：正文字号应为 {expect.body_size}pt，实际为 {size or '未设置'}",
                )
            )
            break

    if expect.line_spacing is not None:
        for paragraph in body:
            spacing = resolver.line_spacing(paragraph.style)
            if spacing is None or abs(spacing - expect.line_spacing) > 0.01:
                issues.append(
                    Issue(
                        rule="CV-003",
                        line=_index_of(doc, paragraph),
                        column=1,
                        message=f"第 {_index_of(doc, paragraph)} 段：正文行距应为 {expect.line_spacing}，实际为 {spacing or '未设置'}",
                    )
                )
                break

    for paragraph in doc.paragraphs:
        if paragraph.style.name not in HEADING1_STYLES or not paragraph.text.strip():
            continue
        fonts = resolver.fonts(paragraph.style)
        got = _body_font(fonts)
        size = resolver.size(paragraph.style)
        if got != expect.heading1_font or size is None or abs(size - expect.heading1_size) > 0.1:
            issues.append(
                Issue(
                    rule="CV-004",
                    line=_index_of(doc, paragraph),
                    column=1,
                    message=(
                        f"第 {_index_of(doc, paragraph)} 段：一级标题应为 "
                        f"{expect.heading1_font} {expect.heading1_size}pt，实际为 {got or '未设置'} {size or '-'}pt"
                    ),
                )
            )
        break

    if expect.require_toc and not _has_toc(path):
        issues.append(Issue(rule="CV-005", line=1, column=1, message="未找到目录（TOC 域）"))

    return issues
