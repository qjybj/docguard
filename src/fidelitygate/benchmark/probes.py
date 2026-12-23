"""样式探针：定义要核对的样式维度，并从 docx 读取有效值做 pass/fail 判定。

探针只读“样式层的有效值”（主题字体、docDefaults、basedOn 链合并之后的结果），
样式是否存在、字体、字号、行距以及目录域是否生成，都是矩阵里的一格。
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path

from docx.oxml.ns import qn
from lxml import etree

from ..docx_style import open_docx

# (样式名, 字体探针读取的字符集, 样式类型)
STYLE_DEFS = (
    ("Normal", "eastAsia", "paragraph"),
    ("Body Text", "eastAsia", "paragraph"),
    ("First Paragraph", "eastAsia", "paragraph"),
    ("Heading 1", "eastAsia", "paragraph"),
    ("Heading 2", "eastAsia", "paragraph"),
    ("Heading 3", "eastAsia", "paragraph"),
    ("Table Caption", "eastAsia", "paragraph"),
    ("Verbatim Char", "ascii", "character"),
)
PARAGRAPH_PROPS = ("font", "size", "spacing")
CHARACTER_PROPS = ("font", "size")


@dataclass(frozen=True)
class Probe:
    id: str
    style: str | None
    prop: str  # font / size / spacing / toc
    script: str | None = None


def _slug(name: str) -> str:
    return name.lower().replace(" ", "_")


PROBES: tuple[Probe, ...] = tuple(
    Probe(f"{_slug(style)}.{prop}", style, prop, script)
    for style, script, kind in STYLE_DEFS
    for prop in (PARAGRAPH_PROPS if kind == "paragraph" else CHARACTER_PROPS)
) + (Probe("toc.present", None, "toc"),)

PROBE_IDS = tuple(probe.id for probe in PROBES)


def has_toc(path: Path) -> bool:
    """docx 中是否存在 TOC 域。"""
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


def _source_dict(source) -> dict:
    return {
        "value": source.value,
        "source_style": source.style,
        "theme_attr": source.theme_attr,
        "level": source.level,
    }


def measure_docx(path: Path) -> dict:
    """读取 docx 中各探针样式的有效字体/字号/行距，并记录来源。"""
    doc, resolver = open_docx(path)
    counts: dict[str, int] = {}
    for paragraph in doc.paragraphs:
        if paragraph.text.strip():
            counts[paragraph.style.name] = counts.get(paragraph.style.name, 0) + 1

    styles: dict[str, dict] = {}
    for name, script, kind in STYLE_DEFS:
        style = next((item for item in doc.styles if item.name == name), None)
        if style is None:
            styles[name] = {"present": False}
            continue
        _fonts, font_sources = resolver.fonts_with_sources(style)
        item = {
            "present": True,
            "type": kind,
            "fonts": {key: _source_dict(value) for key, value in font_sources.items()},
            "size": _source_dict(resolver.size_source(style)),
            "paragraph_count": counts.get(name, 0),
        }
        if kind == "paragraph":
            item["spacing"] = _source_dict(resolver.line_spacing_source(style))
        styles[name] = item

    return {
        "path": str(path),
        "styles": styles,
        "toc_present": has_toc(path),
        "paragraph_styles": dict(sorted(counts.items())),
    }


def _lookup(styles: dict, probe: Probe):
    item = styles.get(probe.style or "")
    if not item or not item.get("present"):
        return None, "style missing"
    if probe.prop == "font":
        info = item.get("fonts", {}).get(probe.script or "")
        if info is None:
            return None, "font not resolved"
        return info.get("value"), info
    info = item.get(probe.prop)
    if info is None:
        return None, "property not resolved"
    return info.get("value"), info


def _matches(prop: str, actual, expected) -> bool:
    if actual is None or expected is None:
        return False
    if prop in ("size", "spacing"):
        try:
            return abs(float(actual) - float(expected)) <= 0.01
        except (TypeError, ValueError):
            return False
    return str(actual).strip() == str(expected).strip()


def evaluate_measure(measure: dict, contract: dict) -> dict:
    """把一次测量的结果按契约判成 pass/fail 矩阵的一行。"""
    cells: dict[str, dict] = {}
    for probe in PROBES:
        expected = contract.get(probe.id)
        if probe.prop == "toc":
            actual = bool(measure.get("toc_present"))
            cells[probe.id] = {
                "status": "pass" if actual == bool(expected) else "fail",
                "expected": expected,
                "actual": actual,
            }
            continue
        value, info = _lookup(measure.get("styles", {}), probe)
        cell = {
            "status": "pass" if _matches(probe.prop, value, expected) else "fail",
            "expected": expected,
            "actual": value,
        }
        if isinstance(info, dict):
            cell["source"] = info.get("source_style")
            cell["theme_attr"] = info.get("theme_attr")
            cell["level"] = info.get("level")
        elif info:
            cell["detail"] = info
        cells[probe.id] = cell
    return cells


def extract_contract(path: Path) -> dict:
    """从基准模板提取契约：各探针的期望值。

    toc.present 固定要求为 True（--toc 转换后必须存在目录域），
    其余探针取基准模板自身的有效值。
    """
    measure = measure_docx(path)
    contract: dict = {}
    for probe in PROBES:
        if probe.prop == "toc":
            contract[probe.id] = True
            continue
        value, _info = _lookup(measure["styles"], probe)
        contract[probe.id] = value
    return contract


def aggregate_cells(cells_per_sample: list[dict]) -> dict:
    """同一变体下多份样例的矩阵：任一样例失败即失败，否则通过。"""
    matrix: dict[str, dict] = {}
    for probe_id in PROBE_IDS:
        entries = [
            cells[probe_id]
            for cells in cells_per_sample
            if probe_id in cells and cells[probe_id].get("status") != "na"
        ]
        if not entries:
            matrix[probe_id] = {"status": "n/a", "expected": None, "actual": None}
            continue
        failed = [entry for entry in entries if entry.get("status") != "pass"]
        matrix[probe_id] = dict(failed[0] if failed else entries[0])
    return matrix


def summarize_matrix(matrix: dict) -> dict:
    """统计一个变体的探针矩阵（probe_id -> cell）。"""
    counts = {"pass": 0, "fail": 0, "na": 0}
    for cell in matrix.values():
        status = cell.get("status", "fail")
        counts[status] = counts.get(status, 0) + 1
    evaluated = counts["pass"] + counts["fail"]
    return {
        "pass": counts["pass"],
        "fail": counts["fail"],
        "na": counts["na"],
        "cells": evaluated,
        "pass_rate": round(counts["pass"] / evaluated, 4) if evaluated else 0.0,
    }
