"""docx 保真校验：把产物和模板期望逐项比对，并记录有效值来源。

FidelityGate 的 MVP 不只回答“哪里不对”，还回答“为什么不对、该改哪一层”：
同一原因导致的多个段落合并成一个 Finding，repair-plan 再按 Finding 生成最小动作。
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from docx.oxml.ns import qn
from lxml import etree

from .docx_style import ValueSource, open_docx
from .model import Issue

BODY_STYLES = {"Normal", "Body Text", "First Paragraph", "Body Text Indent"}
HEADING1_STYLES = {"Heading 1"}

_SUBJECTS = {
    "CV-001": "正文字体",
    "CV-002": "正文字号",
    "CV-003": "正文行距",
    "CV-004": "一级标题",
    "CV-005": "目录",
    "CV-006": "局部直接格式",
}


@dataclass
class Expectation:
    body_font: str = "宋体"
    body_size: float = 12.0
    line_spacing: float | None = 1.5
    heading1_font: str = "黑体"
    heading1_size: float = 16.0
    require_toc: bool = True


@dataclass
class FidelityFinding:
    """一个根因组：同一规则、同一来源、同一实际值的问题合并在一起。"""

    rule: str
    prop: str
    expected: str
    actual: str
    style: str
    source_style: str
    source_kind: str
    theme_attr: str | None
    count: int
    paragraphs: list[int] = field(default_factory=list)
    message: str = ""
    action: str = ""
    action_target: str = ""
    runs: int = 0
    samples: list[str] = field(default_factory=list)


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


def _fmt_size(value: float | None) -> str:
    return f"{value:g}pt" if value is not None else "未设置"


def _fmt_spacing(value: float | None) -> str:
    return f"{value:g}" if value is not None else "未设置"


def _run_script(text: str) -> str:
    """CJK 内容按 eastAsia 字体读；其余按 ascii 读。"""
    for char in text:
        if "\u3400" <= char <= "\u4dbf" or "\u4e00" <= char <= "\u9fff":
            return "eastAsia"
    return "ascii"


def _sample_text(text: str, limit: int = 24) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1] + "…"


def _size_matches(value: object, expected: float) -> bool:
    return isinstance(value, (int, float)) and abs(float(value) - expected) <= 0.1


def _pick_font(resolver, style) -> tuple[str | None, ValueSource | None, str]:
    fonts, sources = resolver.fonts_with_sources(style)
    script = "eastAsia" if fonts.get("eastAsia") else "ascii"
    return fonts.get(script), sources.get(script), script


def _source_parts(source: ValueSource | None) -> tuple[str, str, str | None]:
    if source is None:
        return "missing", "missing", None
    if source.level == "run":
        return "run", "run", source.theme_attr
    if source.level == "character":
        return "character_style", source.style, source.theme_attr
    if source.theme_attr:
        return "theme", source.style, source.theme_attr
    if source.style == "docDefaults":
        return "doc_defaults", "docDefaults", None
    return "template_style", source.style, None


def _source_label(source: ValueSource | None) -> str:
    return source.label if source is not None else "未设置"


def _action_for_run(prop: str, expected: str, source: ValueSource | None) -> str:
    kind = "字体" if prop == "font" else "字号"
    if source is None:
        return f"显式设置该 run 的{kind}为 {expected}"
    if source.level == "run":
        return f"移除该 run 的直接{kind}设置，回到段落/字符样式（期望 {expected}）"
    if source.level == "character":
        return (
            f"检查字符样式 {source.style} 的{kind}定义，或移除该字符样式应用"
            f"（期望 {expected}）"
        )
    return f"检查该 run 的{kind}来源并改回 {expected}"


def _action_for(
    prop: str, expected: str, source: ValueSource | None, target: str | None = None
) -> str:
    kind = "字体" if prop == "font" else "字号" if prop == "font_size" else "行距"
    style_target = target or (source.style if source is not None else "参考模板")
    same_target = target is None or source is None or target == source.style
    if source is None:
        return f"在参考模板样式 {style_target} 中显式设置{kind}为 {expected}"
    if source.theme_attr:
        if same_target:
            return (
                f"修改参考模板样式 {style_target}：显式设置{kind}为 {expected}，"
                f"并移除主题属性 {source.theme_attr}"
            )
        return (
            f"在参考模板样式 {style_target} 中显式设置{kind}为 {expected}"
            f"（当前值来自 theme:{source.theme_attr} via {source.style}）"
        )
    if source.style == "docDefaults" and same_target:
        return f"修改参考模板 docDefaults：设置{kind}为 {expected}"
    return f"修改参考模板样式 {style_target}：设置{kind}为 {expected}"


def collect_fidelity_findings(path: Path, expect: Expectation | None = None) -> list[FidelityFinding]:
    """返回按“规则 + 来源 + 实际值”合并后的保真问题。"""
    expect = expect or Expectation()
    doc, resolver = open_docx(path)
    paragraphs = list(enumerate(doc.paragraphs, start=1))

    # key -> [count, paragraphs, style, source, expected, actual, prop, rule]
    records: dict[tuple, dict] = {}

    def record(
        rule: str,
        prop: str,
        expected: str,
        actual: str,
        paragraph,
        style_name: str,
        source: ValueSource | None,
        index: int,
        *,
        run_level: bool = False,
        sample: str | None = None,
    ) -> None:
        kind, source_style, theme_attr = _source_parts(source)
        key = (rule, prop, style_name, source_style, kind, theme_attr, expected, actual)
        item = records.get(key)
        if item is None:
            item = {
                "rule": rule,
                "prop": prop,
                "expected": expected,
                "actual": actual,
                "style": style_name,
                "source_style": source_style,
                "source_kind": kind,
                "theme_attr": theme_attr,
                "source": source,
                "count": 0,
                "paragraphs": [],
                "runs": 0,
                "samples": [],
            }
            records[key] = item
        if run_level:
            item["runs"] += 1
            if sample and len(item["samples"]) < 20:
                item["samples"].append(sample)
            if index not in item["paragraphs"]:
                item["paragraphs"].append(index)
                item["count"] += 1
        else:
            item["count"] += 1
            item["paragraphs"].append(index)

    def scan_runs(
        paragraph,
        style,
        style_name: str,
        expected_font: str,
        expected_size: float,
        index: int,
    ) -> None:
        """检测段落内 run 级覆盖；只在局部值既偏离期望、又偏离段落样式时报告。"""
        paragraph_fonts = resolver.fonts_with_sources(style)[0]
        paragraph_size = resolver.size_source(style).value
        for run in paragraph.runs:
            text = run.text.strip()
            if not text:
                continue
            script = _run_script(text)
            sample = _sample_text(text)
            run_fonts, run_sources = resolver.run_fonts_with_sources(run, style)
            run_font = run_fonts.get(script)
            paragraph_font = paragraph_fonts.get(script)
            if run_font != expected_font and run_font != paragraph_font:
                record(
                    "CV-006",
                    "font",
                    expected_font,
                    run_font or "未设置",
                    paragraph,
                    style_name,
                    run_sources.get(script),
                    index,
                    run_level=True,
                    sample=sample,
                )
            run_size_source = resolver.run_size_source(run, style)
            run_size = run_size_source.value
            if not _size_matches(run_size, expected_size) and not _size_matches(
                run_size, paragraph_size
            ):
                record(
                    "CV-006",
                    "font_size",
                    _fmt_size(expected_size),
                    _fmt_size(run_size if isinstance(run_size, (int, float)) else None),
                    paragraph,
                    style_name,
                    run_size_source,
                    index,
                    run_level=True,
                    sample=sample,
                )

    for index, paragraph in paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style = paragraph.style
        style_name = style.name

        if style_name in BODY_STYLES and not _is_code_paragraph(paragraph):
            got_font, source, _script = _pick_font(resolver, style)
            if got_font != expect.body_font:
                record(
                    "CV-001",
                    "font",
                    expect.body_font,
                    got_font or "未设置",
                    paragraph,
                    style_name,
                    source,
                    index,
                )

            size_source = resolver.size_source(style)
            actual_size = size_source.value
            if actual_size is None or abs(float(actual_size) - expect.body_size) > 0.1:
                record(
                    "CV-002",
                    "font_size",
                    _fmt_size(expect.body_size),
                    _fmt_size(actual_size if isinstance(actual_size, (int, float)) else None),
                    paragraph,
                    style_name,
                    size_source,
                    index,
                )

            if expect.line_spacing is not None:
                spacing_source = resolver.line_spacing_source(style)
                actual_spacing = spacing_source.value
                if actual_spacing is None or (
                    isinstance(actual_spacing, (int, float))
                    and abs(float(actual_spacing) - expect.line_spacing) > 0.01
                ):
                    record(
                        "CV-003",
                        "line_spacing",
                        _fmt_spacing(expect.line_spacing),
                        _fmt_spacing(
                            actual_spacing if isinstance(actual_spacing, (int, float)) else None
                        ),
                        paragraph,
                        style_name,
                        spacing_source,
                        index,
                    )
            scan_runs(paragraph, style, style_name, expect.body_font, expect.body_size, index)

        if style_name in HEADING1_STYLES:
            got_font, source, _script = _pick_font(resolver, style)
            if got_font != expect.heading1_font:
                record(
                    "CV-004",
                    "font",
                    expect.heading1_font,
                    got_font or "未设置",
                    paragraph,
                    style_name,
                    source,
                    index,
                )
            size_source = resolver.size_source(style)
            actual_size = size_source.value
            if actual_size is None or abs(float(actual_size) - expect.heading1_size) > 0.1:
                record(
                    "CV-004",
                    "font_size",
                    _fmt_size(expect.heading1_size),
                    _fmt_size(actual_size if isinstance(actual_size, (int, float)) else None),
                    paragraph,
                    style_name,
                    size_source,
                    index,
                )
            scan_runs(
                paragraph,
                style,
                style_name,
                expect.heading1_font,
                expect.heading1_size,
                index,
            )

    findings: list[FidelityFinding] = []
    for item in records.values():
        subject = _SUBJECTS[item["rule"]]
        is_run_override = item["rule"] == "CV-006"
        if is_run_override:
            subject = "局部字体覆盖" if item["prop"] == "font" else "局部字号覆盖"
        elif item["rule"] == "CV-004":
            subject += "字体" if item["prop"] == "font" else "字号"
        if is_run_override:
            sample_text = ""
            if item["samples"]:
                sample_text = "；样例：" + "、".join(
                    f"「{sample}」" for sample in item["samples"][:3]
                )
            message = (
                f"{subject}：实际为 {item['actual']}，期望 {item['expected']}"
                f"（{item['count']} 段 / {item['runs']} 处 run；"
                f"来源：{_source_label(item['source'])}{sample_text}）"
            )
        else:
            message = (
                f"{subject}应为 {item['expected']}，实际为 {item['actual']}"
                f"（{item['count']} 段；来源：{_source_label(item['source'])}）"
            )
        action_target = item["source_style"]
        if item["source_style"] == "missing":
            action_target = item["style"] or action_target
        if item["rule"] == "CV-004":
            # 一级标题与正文的期望不同；即使值继承自 Normal，也不能把 Normal 改成标题字体。
            action_target = item["style"]
        if is_run_override:
            action_target = "run" if item["source_kind"] == "run" else f"char:{item['source_style']}"
            action = _action_for_run(item["prop"], item["expected"], item["source"])
        else:
            action = _action_for(
                item["prop"], item["expected"], item["source"], target=action_target
            )
        findings.append(
            FidelityFinding(
                rule=item["rule"],
                prop=item["prop"],
                expected=item["expected"],
                actual=item["actual"],
                style=item["style"],
                source_style=item["source_style"],
                source_kind=item["source_kind"],
                theme_attr=item["theme_attr"],
                count=item["count"],
                paragraphs=item["paragraphs"],
                message=message,
                action=action,
                action_target=action_target,
                runs=item["runs"],
                samples=item["samples"],
            )
        )

    if expect.require_toc and not _has_toc(path):
        findings.append(
            FidelityFinding(
                rule="CV-005",
                prop="toc",
                expected="存在 TOC 域",
                actual="未找到",
                style="",
                source_style="pipeline",
                source_kind="pipeline",
                theme_attr=None,
                count=1,
                paragraphs=[1],
                message="未找到目录（TOC 域）",
                action="转换时启用 --toc，或生成后在 Word 中插入并更新目录域",
                action_target="pandoc",
            )
        )

    findings.sort(key=lambda item: (item.rule, item.paragraphs[0] if item.paragraphs else 1))
    return findings


def verify_docx(path: Path, expect: Expectation | None = None) -> list:
    """兼容旧接口：返回带归因字段的 Issue 列表。"""
    findings = collect_fidelity_findings(path, expect)
    issues: list[Issue] = []
    for finding in findings:
        issues.append(
            Issue(
                rule=finding.rule,
                line=finding.paragraphs[0] if finding.paragraphs else 1,
                column=1,
                message=finding.message,
                cause=finding.source_kind,
                evidence=(
                    f"source={finding.source_style}; kind={finding.source_kind}; "
                    f"count={finding.count}; theme_attr={finding.theme_attr or '-'}"
                    + (
                        f"; runs={finding.runs}; samples={'; '.join(finding.samples[:3])}"
                        if finding.runs
                        else ""
                    )
                ),
                action=finding.action,
            )
        )
    return issues
