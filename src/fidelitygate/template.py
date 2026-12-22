"""参考模板（reference.docx）的转换契约体检与最小模板修复。"""

from __future__ import annotations

import shutil
from pathlib import Path

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

from .docx_style import (
    SCRIPTS,
    THEME_ATTR,
    StyleResolver,
    find_style_cycles,
    open_docx,
    theme_attributes,
)
from .model import Issue
from .verify import Expectation

REQUIRED_STYLES = (
    "Normal",
    "Body Text",
    "First Paragraph",
    "Heading 1",
    "Heading 2",
    "Heading 3",
    "Caption",
    "Table Caption",
    "Image Caption",
    "Verbatim Char",
    "TOC Heading",
)
BODY_STYLE_NAMES = ("Normal", "Body Text", "First Paragraph", "Body Text Indent")
BODY_COMPARE = ("Body Text", "First Paragraph", "Body Text Indent")

# TPL-005/007 判定用的常量。A4 纵向 11906×16838 twips（210×297 mm）。
PAGE_A4 = (11906, 16838)
PAGE_SIZE_TOLERANCE = 100
MARGIN_SIDES = ("top", "bottom", "left", "right")
CAPTION_STYLES = ("Caption", "Table Caption", "Image Caption")


def _twips_to_mm(value: int) -> float:
    return round(value / 1440 * 25.4, 1)


def _sections(doc) -> list:
    """body 里的全部 sectPr：末尾的 plus 段落级分节符。"""
    return doc.element.body.findall(".//" + qn("w:sectPr"))


def _page_size(sect_pr) -> tuple[int, int] | None:
    node = sect_pr.find(qn("w:pgSz"))
    if node is None:
        return None
    width, height = node.get(qn("w:w")), node.get(qn("w:h"))
    try:
        return int(width), int(height)
    except (TypeError, ValueError):
        return None


def _page_margins(sect_pr) -> dict | None:
    node = sect_pr.find(qn("w:pgMar"))
    if node is None:
        return None
    margins: dict[str, int | None] = {}
    for side in MARGIN_SIDES:
        raw = node.get(qn("w:" + side))
        try:
            margins[side] = int(raw) if raw is not None else None
        except (TypeError, ValueError):
            margins[side] = None
    return margins


def _is_a4(size: tuple[int, int] | None) -> bool:
    if size is None:
        return False
    width, height = sorted(size)
    expected_width, expected_height = sorted(PAGE_A4)
    return (
        abs(width - expected_width) <= PAGE_SIZE_TOLERANCE
        and abs(height - expected_height) <= PAGE_SIZE_TOLERANCE
    )


def _page_setup_issues(doc) -> list:
    """TPL-005：纸张、页边距与分节不一致，会让转换后的页面契约不可控。"""
    sections = _sections(doc)
    if not sections:
        return [
            Issue(
                rule="TPL-005",
                line=1,
                column=1,
                message="模板缺少 sectPr，纸张与页边距完全取 Word 默认值",
                cause="template_page",
                evidence="sectPr=0",
                action="在模板中显式声明纸张尺寸与页边距",
            )
        ]

    issues: list[Issue] = []
    signatures: list[tuple] = []
    for index, sect_pr in enumerate(sections, 1):
        label = f"第 {index} 节" if len(sections) > 1 else "模板"
        size = _page_size(sect_pr)
        margins = _page_margins(sect_pr)
        if size is None:
            issues.append(
                Issue(
                    rule="TPL-005",
                    line=1,
                    column=1,
                    message=f"{label}未声明纸张尺寸（pgSz），转换后取 Word 默认纸张",
                    cause="template_page",
                    evidence=f"section={index}; pgSz=missing",
                    action="在模板中显式设置 A4 纸张（210×297 mm）",
                )
            )
        elif not _is_a4(size):
            issues.append(
                Issue(
                    rule="TPL-005",
                    line=1,
                    column=1,
                    message=(
                        f"{label}纸张不是 A4：{_twips_to_mm(size[0])}×{_twips_to_mm(size[1])} mm"
                    ),
                    cause="template_page",
                    evidence=f"section={index}; pgSz={size[0]}x{size[1]}",
                    action="把纸张改为 A4，或确认学校/期刊确实要求其它开本",
                )
            )
        if margins is None:
            issues.append(
                Issue(
                    rule="TPL-005",
                    line=1,
                    column=1,
                    message=f"{label}未声明页边距（pgMar），转换后取 Word 默认页边距",
                    cause="template_page",
                    evidence=f"section={index}; pgMar=missing",
                    action="在模板中显式设置上下左右页边距",
                )
            )
        else:
            missing = [side for side in MARGIN_SIDES if margins.get(side) is None]
            zeros = [side for side in MARGIN_SIDES if margins.get(side) == 0]
            if missing:
                issues.append(
                    Issue(
                        rule="TPL-005",
                        line=1,
                        column=1,
                        message=f"{label}页边距未完整声明，缺少：{'、'.join(missing)}",
                        cause="template_page",
                        evidence=f"section={index}; pgMar_missing={','.join(missing)}",
                        action="补齐四边页边距，避免 Word 回退到默认值",
                    )
                )
            if zeros:
                issues.append(
                    Issue(
                        rule="TPL-005",
                        line=1,
                        column=1,
                        message=f"{label}页边距为 0：{'、'.join(zeros)}",
                        cause="template_page",
                        evidence=f"section={index}; pgMar_zero={','.join(zeros)}",
                        action="设置合理的页边距，0 边距会让装订与页眉页脚内容被裁掉",
                    )
                )
        signatures.append((size, tuple(sorted((margins or {}).items()))))

    if len(sections) > 1 and len(set(signatures)) > 1:
        issues.append(
            Issue(
                rule="TPL-005",
                line=1,
                column=1,
                message=f"模板包含 {len(sections)} 节，且各节页面设置不一致",
                cause="template_page",
                evidence=f"sections={len(sections)}; distinct_setups={len(set(signatures))}",
                action="统一各节纸张与页边距，或确认分节是有意设计",
            )
        )
    return issues


def _default_reference(sect_pr, tag: str):
    for reference in sect_pr.findall(qn(tag)):
        if reference.get(qn("w:type"), "default") == "default":
            return reference
    return None


def _related_element(doc, rel_id: str | None):
    if not rel_id:
        return None
    part = doc.part.related_parts.get(rel_id)
    return None if part is None else part.element


def _page_field_present(element) -> bool:
    for node in element.iter(qn("w:fldSimple")):
        if "PAGE" in (node.get(qn("w:instr")) or "").upper():
            return True
    for node in element.iter(qn("w:instrText")):
        if "PAGE" in (node.text or "").upper():
            return True
    return False


def _has_visible_content(element) -> bool:
    if any((node.text or "").strip() for node in element.iter(qn("w:t"))):
        return True
    for tag in ("w:drawing", "w:pict", "w:fldSimple", "w:instrText"):
        if element.find(".//" + qn(tag)) is not None:
            return True
    return False


def _header_footer_issues(doc) -> list:
    """TPL-006：页脚页码字段与空页眉，转换后最容易整篇丢页码。"""
    sections = _sections(doc)
    issues: list[Issue] = []
    for index, sect_pr in enumerate(sections, 1):
        label = f"第 {index} 节" if len(sections) > 1 else "模板"
        footer_ref = _default_reference(sect_pr, "w:footerReference")
        if footer_ref is None:
            issues.append(
                Issue(
                    rule="TPL-006",
                    line=1,
                    column=1,
                    message=f"{label}未定义页脚，转换后没有页码",
                    cause="template_header_footer",
                    evidence=f"section={index}; footerReference=missing",
                    action="在页脚插入 PAGE 页码字段，或运行 template-fix 自动补",
                )
            )
        else:
            element = _related_element(doc, footer_ref.get(qn("r:id")))
            if element is None:
                issues.append(
                    Issue(
                        rule="TPL-006",
                        line=1,
                        column=1,
                        message=f"{label}页脚引用指向不存在的部件",
                        cause="template_header_footer",
                        evidence=f"section={index}; footerReference=broken",
                        action="重新插入页脚部件，修复悬空的页脚引用",
                    )
                )
            elif not _page_field_present(element):
                issues.append(
                    Issue(
                        rule="TPL-006",
                        line=1,
                        column=1,
                        message=f"{label}页脚不含 PAGE 页码字段",
                        cause="template_header_footer",
                        evidence=f"section={index}; page_field=missing",
                        action="在页脚插入 PAGE 字段，或运行 template-fix 自动补",
                    )
                )

        header_ref = _default_reference(sect_pr, "w:headerReference")
        if header_ref is None:
            continue
        element = _related_element(doc, header_ref.get(qn("r:id")))
        if element is not None and not _has_visible_content(element):
            issues.append(
                Issue(
                    rule="TPL-006",
                    line=1,
                    column=1,
                    message=f"{label}页眉已声明但内容为空",
                    cause="template_header_footer",
                    evidence=f"section={index}; header=empty",
                    action="删除空页眉引用，或补上页眉内容",
                )
            )
    return issues


def _has_explicit_font(style) -> bool:
    """样式自身或非 Normal 的祖先里，是否显式写了字体或字号。"""
    current = style
    while current is not None:
        if current.name == "Normal":
            return False
        rpr = current.element.find(qn("w:rPr"))
        if rpr is not None and (
            rpr.find(qn("w:rFonts")) is not None or rpr.find(qn("w:sz")) is not None
        ):
            return True
        current = current.base_style
    return False


def _has_dangling_base(style) -> bool:
    return style.element.find(qn("w:basedOn")) is not None and style.base_style is None


def _caption_style_issues(styles: dict, resolver: StyleResolver) -> list:
    """TPL-007：表格与题注样式名存在，但实际值全部继承 Normal。"""
    issues: list[Issue] = []
    for name in CAPTION_STYLES:
        style = styles.get(name)
        if style is None:
            continue  # 缺失由 TPL-003 负责
        if _has_dangling_base(style):
            issues.append(
                Issue(
                    rule="TPL-007",
                    line=1,
                    column=1,
                    message=f"样式 {name} 的 basedOn 指向不存在的样式",
                    cause="template_style",
                    evidence=f"style={name}; basedOn=broken",
                    action=f"修正或删除 {name} 的 basedOn 关系",
                )
            )
            continue
        if _has_explicit_font(style):
            continue
        font = resolver.fonts(style).get("eastAsia") or "未设置"
        size = resolver.size(style)
        issues.append(
            Issue(
                rule="TPL-007",
                line=1,
                column=1,
                message=(
                    f"样式 {name} 未显式定义字体/字号，当前值完全继承 Normal"
                    f"（{font} {size if size is not None else '未设置'}）"
                ),
                cause="template_style",
                evidence=f"style={name}; explicit_font=no; base=Normal",
                action=f"在 {name} 中显式设置字体与字号，避免 Normal 变更时连带漂移",
            )
        )
    return issues



def _font_value(resolver: StyleResolver, style) -> str | None:
    fonts = resolver.fonts(style)
    return fonts.get("eastAsia") or fonts.get("ascii")


def _spacing_value(resolver: StyleResolver, style) -> float | None:
    value = resolver.line_spacing_source(style).value
    return value if isinstance(value, (int, float)) else None


def template_check(path: Path) -> list[Issue]:
    """检查模板中会让 pandoc 转换变得不可控的样式风险。"""
    doc, resolver = open_docx(path)
    styles = {style.name: style for style in doc.styles}
    issues: list[Issue] = []

    # TPL-001: 主题字体属性残留。pandoc / Word 会优先读主题或显式属性，
    # 模板作者以为改了 font.name，实际可能没有写到样式里。
    for name in REQUIRED_STYLES:
        style = styles.get(name)
        if style is None:
            continue
        attrs = theme_attributes(style)
        if attrs:
            detail = ", ".join(f"{key}={value}" for key, value in sorted(attrs.items()))
            issues.append(
                Issue(
                    rule="TPL-001",
                    line=1,
                    column=1,
                    message=f"样式 {name} 含主题字体属性：{detail}",
                    cause="theme",
                    evidence=f"style={name}; theme_attributes={detail}",
                    action=f"在 {name} 中显式设置字体并移除主题字体属性",
                )
            )

    # TPL-002: 正文样式族不一致。Body Text / First Paragraph 与 Normal 不同，
    # 会让同一篇文档中的“正文”出现不同字号或行距。
    normal = styles.get("Normal")
    if normal is not None:
        expected_font = _font_value(resolver, normal)
        expected_size = resolver.size(normal)
        expected_spacing = _spacing_value(resolver, normal)
        for name in BODY_COMPARE:
            style = styles.get(name)
            if style is None:
                continue
            diffs: list[str] = []
            got_font = _font_value(resolver, style)
            if got_font != expected_font:
                diffs.append(f"字体 {got_font or '未设置'} != {expected_font or '未设置'}")
            got_size = resolver.size(style)
            if got_size is None or expected_size is None or abs(got_size - expected_size) > 0.1:
                diffs.append(f"字号 {got_size or '未设置'} != {expected_size or '未设置'}")
            got_spacing = _spacing_value(resolver, style)
            if (
                expected_spacing is not None
                and (got_spacing is None or abs(got_spacing - expected_spacing) > 0.01)
            ):
                diffs.append(f"行距 {got_spacing or '未设置'} != {expected_spacing}")
            if diffs:
                issues.append(
                    Issue(
                        rule="TPL-002",
                        line=1,
                        column=1,
                        message=f"正文样式 {name} 与 Normal 不一致：{'；'.join(diffs)}",
                        cause="template_style",
                        evidence=f"style={name}; base=Normal; " + "; ".join(diffs),
                        action=f"让 {name} 与 Normal 保持一致，或在模板中明确它是有意差异",
                    )
                )

    # TPL-003: 必需样式缺失。pandoc 会按内置样式名映射，缺了会落到默认或自动创建。
    missing = [name for name in REQUIRED_STYLES if name not in styles]
    if missing:
        issues.append(
            Issue(
                rule="TPL-003",
                line=1,
                column=1,
                message="模板缺少转换所需样式：" + "、".join(missing),
                cause="missing_style",
                evidence="missing=" + ",".join(missing),
                action="在模板中补齐这些样式，或在转换前明确样式映射",
            )
        )

    # TPL-004: basedOn 循环；样式解析会在这里死循环或回退到错误层级。
    for cycle in find_style_cycles(doc):
        issues.append(
            Issue(
                rule="TPL-004",
                line=1,
                column=1,
                message="样式继承链存在循环：" + " → ".join(cycle),
                cause="style_cycle",
                evidence="cycle=" + "->".join(cycle),
                action="修复相关样式的 basedOn 关系",
            )
        )

    # TPL-005: 纸张、页边距、分节。缺省或异常都会让页面契约落到 Word 默认值。
    issues.extend(_page_setup_issues(doc))

    # TPL-006: 页脚页码字段与空页眉。pandoc 不会替用户补页码。
    issues.extend(_header_footer_issues(doc))

    # TPL-007: 表格/题注样式名存在，但属性全部继承 Normal。
    issues.extend(_caption_style_issues(styles, resolver))

    issues.sort(key=lambda item: item.rule)
    return issues


def _materialize_font(style, resolver: StyleResolver, explicit_font: str | None = None) -> None:
    """移除主题字体属性，并把当前有效字体写成显式值。"""
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    if explicit_font:
        values = {script: explicit_font for script in SCRIPTS}
    else:
        values = resolver.fonts(style)
    for script, value in values.items():
        if value:
            rfonts.set(qn("w:" + script), value)
    for attr in THEME_ATTR.values():
        key = qn("w:" + attr)
        if key in rfonts.attrib:
            del rfonts.attrib[key]


def _apply_expectation(style, resolver: StyleResolver, font: str, size: float, spacing: float | None) -> None:
    _materialize_font(style, resolver, font)
    style.font.size = Pt(size)
    if spacing is not None:
        style.paragraph_format.line_spacing = spacing


def _append_page_field(paragraph) -> None:
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), " PAGE ")
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "1"
    run.append(text)
    field.append(run)
    paragraph._p.append(field)


def _ensure_footer_page_numbers(doc) -> bool:
    """给缺页码的节补页脚 PAGE 域。只补缺，不改已有页脚内容。"""
    touched = False
    for section in doc.sections:
        footer = section.footer
        if _page_field_present(footer._element):
            continue
        paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        _append_page_field(paragraph)
        touched = True
    return touched


def _materialize_caption_styles(styles: dict, resolver: StyleResolver) -> list[str]:
    """把 Table / Caption 等样式的有效字体字号写成显式值，不改变当前渲染结果。"""
    touched: list[str] = []
    normal = styles.get("Normal")
    for name in CAPTION_STYLES:
        style = styles.get(name)
        if style is None or _has_dangling_base(style) or _has_explicit_font(style):
            continue
        rpr = style.element.get_or_add_rPr()
        if rpr.find(qn("w:rFonts")) is None:
            fonts = resolver.fonts(normal if normal is not None else style)
            rfonts = rpr.get_or_add_rFonts()
            for script, value in fonts.items():
                if value:
                    rfonts.set(qn("w:" + script), value)
        if rpr.find(qn("w:sz")) is None and normal is not None:
            size = resolver.size(normal)
            if size is not None:
                style.font.size = Pt(size)
        touched.append(name)
    return touched


def template_fix(
    path: Path,
    expect: Expectation | None = None,
    out: Path | None = None,
    apply: bool = False,
) -> tuple[list[str], Path]:
    """对 reference.docx 做最小、可回退的转换契约加固。

    只做对文档产物可解释的修改：
    - 把正文样式族与 Heading 1 改到期望值；
    - 把所有必需样式里的主题字体属性物化成显式字体，避免“看起来改对了”；
    - 不修改源文档内容，不生成新的样式，不改页面设置。
    """
    expect = expect or Expectation()
    doc, resolver = open_docx(path)
    styles = {style.name: style for style in doc.styles}
    touched: list[str] = []

    for name in REQUIRED_STYLES:
        style = styles.get(name)
        if style is None:
            continue
        if name in BODY_STYLE_NAMES:
            _apply_expectation(style, resolver, expect.body_font, expect.body_size, expect.line_spacing)
            touched.append(name)
        elif name == "Heading 1":
            _apply_expectation(style, resolver, expect.heading1_font, expect.heading1_size, None)
            touched.append(name)
        else:
            attrs = theme_attributes(style)
            if attrs:
                _materialize_font(style, resolver)
                touched.append(name)

    touched.extend(_materialize_caption_styles(styles, resolver))
    if _ensure_footer_page_numbers(doc):
        touched.append("footer(PAGE)")

    if apply:
        backup = path.with_name(path.name + ".bak")
        shutil.copy2(path, backup)
        target = path
    else:
        target = out or path.with_name(path.stem + ".fixed.docx")
        target.parent.mkdir(parents=True, exist_ok=True)

    doc.save(str(target))
    return sorted(set(touched)), target
