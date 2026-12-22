"""解析 docx 的“有效样式”：主题字体、样式继承链、文档默认值。

为什么要这么麻烦：pandoc 默认把字体写在主题（theme）里，
python-docx 的 style.font.name 会返回 None。直接读 font.name 会误判。
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"

SCRIPTS = ("ascii", "hAnsi", "eastAsia", "cs")
THEME_ATTR = {
    "ascii": "asciiTheme",
    "hAnsi": "hAnsiTheme",
    "eastAsia": "eastAsiaTheme",
    "cs": "cstheme",
}


@dataclass
class ValueSource:
    """一个有效值及其来源，用于归因（而不是只报“值不对”）。"""

    value: object
    style: str  # docDefaults / 样式名 / missing
    theme_attr: str | None = None

    @property
    def is_theme(self) -> bool:
        return self.theme_attr is not None

    @property
    def label(self) -> str:
        if self.theme_attr:
            return f"theme:{self.theme_attr} via {self.style}"
        return self.style


@dataclass
class Theme:
    major_latin: str = ""
    major_ea: str = ""
    minor_latin: str = ""
    minor_ea: str = ""

    @classmethod
    def from_docx(cls, path: Path) -> Theme:
        with zipfile.ZipFile(path) as archive:
            name = "word/theme/theme1.xml"
            if name not in archive.namelist():
                return cls()
            root = etree.fromstring(archive.read(name))

        def pick(kind: str):
            element = root.find(f".//{{{A_NS}}}{kind}")
            if element is None:
                return "", ""
            latin = element.find(f"{{{A_NS}}}latin")
            east_asian = element.find(f"{{{A_NS}}}ea")
            return (
                latin.get("typeface", "") if latin is not None else "",
                east_asian.get("typeface", "") if east_asian is not None else "",
            )

        major_latin, major_ea = pick("majorFont")
        minor_latin, minor_ea = pick("minorFont")
        return cls(major_latin, major_ea, minor_latin, minor_ea)

    def resolve(self, theme_name: str) -> str:
        mapping = {
            "majorHAnsi": self.major_latin,
            "majorAscii": self.major_latin,
            "majorBidi": self.major_latin,
            "majorEastAsia": self.major_ea or self.major_latin,
            "minorHAnsi": self.minor_latin,
            "minorAscii": self.minor_latin,
            "minorBidi": self.minor_latin,
            "minorEastAsia": self.minor_ea or self.minor_latin,
        }
        return mapping.get(theme_name, theme_name)


def _rfonts_of_element(rpr) -> dict:
    if rpr is None:
        return {}
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        return {}
    return {key.split("}")[-1]: value for key, value in rfonts.attrib.items()}


def _style_rfonts(style) -> dict:
    return _rfonts_of_element(style.element.find(qn("w:rPr")))


def _doc_default_rfonts(doc) -> dict:
    root = doc.styles.element
    node = root.find(qn("w:docDefaults"))
    if node is None:
        return {}
    node = node.find(qn("w:rPrDefault"))
    if node is None:
        return {}
    return _rfonts_of_element(node.find(qn("w:rPr")))


def _doc_default_size(doc) -> float | None:
    root = doc.styles.element
    node = root.find(qn("w:docDefaults"))
    if node is None:
        return None
    node = node.find(qn("w:rPrDefault"))
    if node is None:
        return None
    node = node.find(qn("w:rPr"))
    if node is None:
        return None
    size = node.find(qn("w:sz"))
    if size is None:
        return None
    return int(size.get(qn("w:val"))) / 2


def theme_attributes(style) -> dict[str, str]:
    """返回样式中残留的主题字体属性（不是最终生效值）。"""
    rfonts = _style_rfonts(style)
    return {
        attr: rfonts[attr]
        for attr in THEME_ATTR.values()
        if rfonts.get(attr)
    }


def find_style_cycles(doc) -> list[list[str]]:
    """找出 basedOn 链上的循环（模板体检用）。"""
    cycles: list[list[str]] = []
    seen: set[tuple[str, ...]] = set()
    for style in doc.styles:
        keys: list[str] = []
        names: list[str] = []
        current = style
        while current is not None:
            key = current.style_id or current.name
            if key in keys:
                cycle = names[keys.index(key) :] + [current.name]
                canonical = tuple(sorted(set(cycle)))
                if canonical not in seen:
                    seen.add(canonical)
                    cycles.append(cycle)
                break
            keys.append(key)
            names.append(current.name)
            current = current.base_style
    return cycles


class StyleResolver:
    def __init__(self, doc, theme: Theme):
        self.doc = doc
        self.theme = theme
        self._defaults = _doc_default_rfonts(doc)

    def chain(self, style) -> list:
        result = []
        current = style
        seen: set[str] = set()
        while current is not None:
            key = current.style_id or current.name
            if key in seen:
                break
            seen.add(key)
            result.append(current)
            current = current.base_style
        return list(reversed(result))  # 从基类到子类

    def fonts_with_sources(self, style) -> tuple[dict, dict]:
        """返回 (各字符集最终字体, 各字符集来源)。显式属性优先于主题属性。"""
        values: dict[str, str] = {}
        sources: dict[str, ValueSource] = {}
        explicit: set[str] = set()

        def merge(rfonts: dict, origin: str):
            for script in SCRIPTS:
                explicit_name = rfonts.get(script)
                theme_name = rfonts.get(THEME_ATTR[script])
                if explicit_name:
                    values[script] = explicit_name
                    sources[script] = ValueSource(explicit_name, origin)
                    explicit.add(script)
                elif theme_name and script not in explicit:
                    value = self.theme.resolve(theme_name)
                    values[script] = value
                    sources[script] = ValueSource(value, origin, theme_name)

        merge(self._defaults, "docDefaults")
        for item in self.chain(style):
            merge(_style_rfonts(item), item.name)
        return values, sources

    def fonts(self, style) -> dict:
        return self.fonts_with_sources(style)[0]

    def size_source(self, style) -> ValueSource:
        for item in reversed(self.chain(style)):
            size = item.font.size
            if size is not None:
                return ValueSource(size.pt, item.name)
        default = _doc_default_size(self.doc)
        if default is not None:
            return ValueSource(default, "docDefaults")
        return ValueSource(None, "missing")

    def size(self, style) -> float | None:
        value = self.size_source(style).value
        return value if isinstance(value, float) else None

    def line_spacing_source(self, style) -> ValueSource:
        for item in reversed(self.chain(style)):
            spacing = item.paragraph_format.line_spacing
            if spacing is None:
                continue
            value = spacing if isinstance(spacing, float) else spacing.pt
            return ValueSource(value, item.name)
        default = _doc_default_line_spacing(self.doc)
        if default is not None:
            return ValueSource(default, "docDefaults")
        return ValueSource(None, "missing")

    def line_spacing(self, style) -> float | None:
        value = self.line_spacing_source(style).value
        return value if isinstance(value, float) else None


def _doc_default_line_spacing(doc) -> float | None:
    root = doc.styles.element
    node = root.find(qn("w:docDefaults"))
    if node is None:
        return None
    node = node.find(qn("w:pPrDefault"))
    if node is None:
        return None
    node = node.find(qn("w:pPr"))
    if node is None:
        return None
    spacing = node.find(qn("w:spacing"))
    if spacing is None:
        return None
    line = spacing.get(qn("w:line"))
    rule = spacing.get(qn("w:lineRule"))
    if line is None or rule != "auto":
        return None
    return int(line) / 240


def open_docx(path: Path):
    doc = Document(str(path))
    theme = Theme.from_docx(path)
    return doc, StyleResolver(doc, theme)
