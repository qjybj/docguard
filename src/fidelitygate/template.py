"""参考模板（reference.docx）的转换契约体检与最小模板修复。"""

from __future__ import annotations

import shutil
from pathlib import Path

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

    if apply:
        backup = path.with_name(path.name + ".bak")
        shutil.copy2(path, backup)
        target = path
    else:
        target = out or path.with_name(path.stem + ".fixed.docx")
        target.parent.mkdir(parents=True, exist_ok=True)

    doc.save(str(target))
    return sorted(set(touched)), target
