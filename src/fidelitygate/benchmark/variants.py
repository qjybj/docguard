"""reference.docx 变体生成器。

6 个变体都用代码从基准模板确定性构造，保证“样例与结果可复现”。
新增变体：在 VARIANTS 里登记一个 VariantSpec，并在 BUILDERS 里加一个 builder。
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

SCRIPTS = ("ascii", "hAnsi", "eastAsia", "cs")
THEME_ATTR = {
    "ascii": "asciiTheme",
    "hAnsi": "hAnsiTheme",
    "eastAsia": "eastAsiaTheme",
    "cs": "cstheme",
}
THEME_VALUE = {
    "ascii": "minorHAnsi",
    "hAnsi": "minorHAnsi",
    "eastAsia": "minorEastAsia",
    "cs": "minorBidi",
}
BODY_FAMILY = ("Normal", "Body Text", "First Paragraph")
THEME_STYLES = (
    "Normal",
    "Body Text",
    "First Paragraph",
    "Heading 1",
    "Heading 2",
    "Heading 3",
    "Table Caption",
)
MISSING_STYLES = (
    "Body Text",
    "First Paragraph",
    "Heading 1",
    "Heading 2",
    "Heading 3",
    "Table Caption",
)


@dataclass(frozen=True)
class VariantSpec:
    id: str
    title: str
    description: str
    expected_failures: tuple[str, ...] = ()


@dataclass
class VariantFile:
    spec: VariantSpec
    path: Path


VARIANTS: tuple[VariantSpec, ...] = (
    VariantSpec(
        id="default",
        title="默认模板",
        description="仓库模板 templates/reference.docx 原样复制，作为契约基准。",
        expected_failures=(),
    ),
    VariantSpec(
        id="explicit-font",
        title="显式字体",
        description=(
            "docDefaults 显式写死宋体，并移除 Normal / Body Text / First Paragraph 自身的 "
            "rFonts，让正文样式族通过显式默认值继承字体。"
        ),
        expected_failures=(),
    ),
    VariantSpec(
        id="theme-residue",
        title="主题属性残留",
        description=(
            "移除 Normal / Body Text / First Paragraph / Heading 1~3 / Table Caption 的显式字体，"
            "只保留 asciiTheme / eastAsiaTheme 等主题属性；有效字体回落到主题 Aptos。"
        ),
        expected_failures=(
            "normal.font",
            "body_text.font",
            "first_paragraph.font",
            "heading_1.font",
            "heading_2.font",
            "heading_3.font",
            "table_caption.font",
        ),
    ),
    VariantSpec(
        id="body-deviation",
        title="Body Text 偏差",
        description="Body Text 字号改为 11pt，与 Normal 及模板契约不一致。",
        expected_failures=("body_text.size",),
    ),
    VariantSpec(
        id="missing-style",
        title="缺失样式",
        description=(
            "删除 Body Text / First Paragraph / Heading 1~3 / Table Caption 六个样式，"
            "观察 pandoc 的回落与样式重建行为。"
        ),
        expected_failures=(
            "body_text.font",
            "body_text.size",
            "body_text.spacing",
            "first_paragraph.font",
            "first_paragraph.size",
            "first_paragraph.spacing",
            "heading_1.font",
            "heading_1.size",
            "heading_1.spacing",
            "heading_2.font",
            "heading_2.size",
            "heading_2.spacing",
            "heading_3.font",
            "heading_3.size",
            "heading_3.spacing",
            "table_caption.font",
            "table_caption.size",
            "table_caption.spacing",
        ),
    ),
    VariantSpec(
        id="style-chain",
        title="样式链",
        description=(
            "新增 Body Chain Base（宋体 10.5pt、1.5 倍行距）并让 Body Text 通过 basedOn 继承它，"
            "验证样式链的有效值解析。"
        ),
        expected_failures=("body_text.size",),
    ),
)


def _style_by_name(doc, name: str):
    return next((style for style in doc.styles if style.name == name), None)


def _donor_rfonts(style, create: bool = False):
    if create:
        return style.element.get_or_add_rPr().get_or_add_rFonts()
    rpr = style.element.find(qn("w:rPr"))
    if rpr is None:
        return None
    return rpr.find(qn("w:rFonts"))


def _docdefaults_rfonts(doc, create: bool = False):
    styles_element = doc.styles.element
    node = styles_element.find(qn("w:docDefaults"))
    if node is None:
        if not create:
            return None
        node = OxmlElement("w:docDefaults")
        styles_element.insert(0, node)
    rpr_default = node.find(qn("w:rPrDefault"))
    if rpr_default is None:
        if not create:
            return None
        rpr_default = OxmlElement("w:rPrDefault")
        node.append(rpr_default)
    rpr = rpr_default.find(qn("w:rPr"))
    if rpr is None:
        if not create:
            return None
        rpr = OxmlElement("w:rPr")
        rpr_default.append(rpr)
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        if not create:
            return None
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    return rfonts


def _strip_theme_attrs(rfonts) -> None:
    if rfonts is None:
        return
    for attr in THEME_ATTR.values():
        rfonts.attrib.pop(qn("w:" + attr), None)


def _theme_only(rfonts) -> None:
    for script in SCRIPTS:
        rfonts.attrib.pop(qn("w:" + script), None)
    for script, attr in THEME_ATTR.items():
        rfonts.set(qn("w:" + attr), THEME_VALUE[script])


def _build_default(base: Path, dest: Path) -> None:
    shutil.copy2(base, dest)


def _build_explicit(base: Path, dest: Path) -> None:
    doc = Document(str(base))
    defaults = _docdefaults_rfonts(doc, create=True)
    for script in SCRIPTS:
        defaults.set(qn("w:" + script), "宋体")
    _strip_theme_attrs(defaults)

    for name in BODY_FAMILY:
        style = _style_by_name(doc, name)
        if style is None:
            continue
        rfonts = _donor_rfonts(style)
        if rfonts is not None:
            rfonts.getparent().remove(rfonts)
    for name in THEME_STYLES:
        style = _style_by_name(doc, name)
        if style is None:
            continue
        _strip_theme_attrs(_donor_rfonts(style))
    doc.save(str(dest))


def _build_theme_residue(base: Path, dest: Path) -> None:
    doc = Document(str(base))
    for name in THEME_STYLES:
        style = _style_by_name(doc, name)
        if style is None:
            continue
        _theme_only(_donor_rfonts(style, create=True))
    doc.save(str(dest))


def _build_body_deviation(base: Path, dest: Path) -> None:
    doc = Document(str(base))
    body_text = _style_by_name(doc, "Body Text")
    if body_text is not None:
        body_text.font.size = Pt(11)
    doc.save(str(dest))


def _build_missing_style(base: Path, dest: Path) -> None:
    doc = Document(str(base))
    for style in list(doc.styles):
        if style.name in MISSING_STYLES:
            element = style.element
            element.getparent().remove(element)
    doc.save(str(dest))


def _build_style_chain(base: Path, dest: Path) -> None:
    doc = Document(str(base))
    chain = doc.styles.add_style("Body Chain Base", WD_STYLE_TYPE.PARAGRAPH)
    chain.font.name = "宋体"
    chain.font.size = Pt(10.5)
    chain.paragraph_format.line_spacing = 1.5
    chain.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")

    body_text = _style_by_name(doc, "Body Text")
    if body_text is not None:
        body_text.base_style = chain
        body_text.font.size = None
    doc.save(str(dest))


BUILDERS = {
    "default": _build_default,
    "explicit-font": _build_explicit,
    "theme-residue": _build_theme_residue,
    "body-deviation": _build_body_deviation,
    "missing-style": _build_missing_style,
    "style-chain": _build_style_chain,
}


def build_variants(
    base: Path, out_dir: Path, only: list[str] | tuple[str, ...] | None = None
) -> list[VariantFile]:
    """把 VARIANTS 里的每个变体构建到 out_dir/variants/<id>.docx。"""
    target = out_dir / "variants"
    target.mkdir(parents=True, exist_ok=True)
    selected = set(only) if only else None
    files: list[VariantFile] = []
    for spec in VARIANTS:
        if selected is not None and spec.id not in selected:
            continue
        builder = BUILDERS.get(spec.id)
        if builder is None:
            raise ValueError(f"未知的模板变体：{spec.id}")
        path = target / f"{spec.id}.docx"
        builder(base, path)
        files.append(VariantFile(spec=spec, path=path))
    return files
