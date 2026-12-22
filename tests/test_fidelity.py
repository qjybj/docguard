import shutil
import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

from fidelitygate.repair import build_repair_plan
from fidelitygate.template import template_check, template_fix
from fidelitygate.verify import Expectation, verify_docx

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "reference.docx"
EXPECT = Expectation(line_spacing=None, require_toc=False)


def find_style(doc, name: str):
    """按样式名取样式，避免 python-docx 把名字当 style_id 的弃用路径。"""
    for style in doc.styles:
        if style.name == name:
            return style
    raise KeyError(name)


def make_normal_doc() -> Document:
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "宋体"
    normal.font.size = Pt(12)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")
    return doc


def add_run_override(doc: Document, *, font: str | None = None, size: float | None = None):
    run = doc.add_paragraph().add_run("正文内容")
    if font is not None:
        run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), font)
    if size is not None:
        run.font.size = Pt(size)
    return run


def make_bad_body(path: Path) -> None:
    shutil.copy2(TEMPLATE, path)
    doc = Document(str(path))
    doc.styles["Body Text"].font.size = Pt(11)
    doc.add_paragraph("正文一", style="Body Text")
    doc.add_paragraph("正文二", style="Body Text")
    doc.save(str(path))


class AttributionTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_verify_attributes_body_size_to_style(self):
        path = self.dir / "bad.docx"
        make_bad_body(path)
        issues = verify_docx(path, EXPECT)
        size_issues = [item for item in issues if item.rule == "CV-002"]
        self.assertTrue(size_issues)
        self.assertTrue(any(item.cause == "template_style" for item in size_issues))
        self.assertTrue(any("Body Text" in (item.evidence or "") for item in size_issues))
        self.assertTrue(any("Body Text" in (item.action or "") for item in size_issues))

    def test_theme_font_is_attributed_to_theme(self):
        doc = Document()
        doc.add_heading("标题", level=1)
        path = self.dir / "theme.docx"
        doc.save(str(path))
        issues = verify_docx(path, Expectation(line_spacing=None, require_toc=False))
        heading_issues = [item for item in issues if item.rule == "CV-004"]
        self.assertTrue(heading_issues)
        self.assertTrue(any(item.cause == "theme" for item in heading_issues))

    def test_heading_inheritance_action_targets_heading_style(self):
        doc = Document()
        normal = doc.styles["Normal"]
        normal.font.name = "宋体"
        normal.font.size = Pt(12)
        normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")

        heading = doc.styles["Heading 1"]
        rfonts = heading.element.get_or_add_rPr().get_or_add_rFonts()
        for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            key = qn("w:" + attr)
            if key in rfonts.attrib:
                del rfonts.attrib[key]
        doc.add_heading("标题", level=1)
        path = self.dir / "heading-inherit.docx"
        doc.save(str(path))
        issues = verify_docx(path, EXPECT)
        heading_issues = [
            item for item in issues if item.rule == "CV-004" and "Heading 1" in (item.action or "")
        ]
        self.assertTrue(heading_issues)

    def test_repair_plan_compresses_body_size(self):
        path = self.dir / "bad.docx"
        make_bad_body(path)
        plan = build_repair_plan(path, EXPECT)
        actions = [item for item in plan["actions"] if item["prop"] == "font_size"]
        self.assertTrue(actions)
        action = actions[0]
        self.assertEqual(action["target"], "Body Text")
        self.assertEqual(action["layer"], "reference_template")
        self.assertIn("CV-002", action["rules"])
        self.assertGreaterEqual(action["fixes"], 2)
        self.assertLess(plan["root_causes"], plan["total_paragraph_issues"])

    def test_run_direct_font_is_attributed(self):
        doc = make_normal_doc()
        add_run_override(doc, font="Arial")
        path = self.dir / "run-font.docx"
        doc.save(str(path))
        issues = verify_docx(path, EXPECT)
        run_issues = [item for item in issues if item.rule == "CV-006" and item.cause == "run"]
        self.assertTrue(run_issues)
        self.assertIn("Arial", run_issues[0].message)
        self.assertIn("「正文内容」", run_issues[0].message)
        self.assertIn("run:direct", run_issues[0].message)

    def test_run_direct_size_is_attributed_and_planned(self):
        doc = make_normal_doc()
        add_run_override(doc, size=10)
        path = self.dir / "run-size.docx"
        doc.save(str(path))
        issues = verify_docx(path, EXPECT)
        run_issues = [item for item in issues if item.rule == "CV-006"]
        self.assertTrue(run_issues)
        self.assertEqual(run_issues[0].cause, "run")

        plan = build_repair_plan(path, EXPECT)
        actions = [item for item in plan["actions"] if "CV-006" in item["rules"]]
        self.assertTrue(actions)
        self.assertEqual(actions[0]["layer"], "output")
        self.assertEqual(actions[0]["target"], "run")

    def test_character_style_override_is_attributed(self):
        doc = make_normal_doc()
        char_style = doc.styles.add_style("RunOverride", WD_STYLE_TYPE.CHARACTER)
        char_style.font.size = Pt(10)
        rfonts = char_style.element.get_or_add_rPr().get_or_add_rFonts()
        for script in ("ascii", "hAnsi", "eastAsia"):
            rfonts.set(qn("w:" + script), "Arial")
        run = doc.add_paragraph().add_run("正文内容")
        run.style = char_style
        path = self.dir / "run-char-style.docx"
        doc.save(str(path))

        issues = verify_docx(path, EXPECT)
        run_issues = [item for item in issues if item.rule == "CV-006"]
        self.assertTrue(run_issues)
        self.assertTrue(any(item.cause == "character_style" for item in run_issues))
        self.assertTrue(any("char:RunOverride" in item.message for item in run_issues))

    def test_clean_run_has_no_cv006(self):
        doc = make_normal_doc()
        doc.add_paragraph("正文内容")
        path = self.dir / "run-clean.docx"
        doc.save(str(path))
        self.assertFalse([item for item in verify_docx(path, EXPECT) if item.rule == "CV-006"])

    def test_run_override_matching_expectation_is_not_reported(self):
        doc = make_normal_doc()
        add_run_override(doc, font="宋体", size=12)
        path = self.dir / "run-compliant.docx"
        doc.save(str(path))
        self.assertFalse([item for item in verify_docx(path, EXPECT) if item.rule == "CV-006"])

    def test_style_level_error_does_not_spawn_run_issue(self):
        doc = Document()
        doc.styles["Normal"].font.size = Pt(10.5)
        doc.add_paragraph("正文")
        path = self.dir / "style-only.docx"
        doc.save(str(path))
        issues = verify_docx(path, EXPECT)
        self.assertTrue(any(item.rule == "CV-002" for item in issues))
        self.assertFalse(any(item.rule == "CV-006" for item in issues))

    def test_repo_template_is_clean(self):
        self.assertEqual(template_check(TEMPLATE), [])

    def test_template_check_and_fix(self):
        path = self.dir / "template.docx"
        shutil.copy2(TEMPLATE, path)
        doc = Document(str(path))
        normal = doc.styles["Normal"]
        rpr = normal.element.get_or_add_rPr()
        rfonts = rpr.get_or_add_rFonts()
        rfonts.set(qn("w:eastAsiaTheme"), "minorEastAsia")
        doc.styles["Body Text"].font.size = Pt(11)
        doc.save(str(path))

        issues = template_check(path)
        rules = {item.rule for item in issues}
        self.assertIn("TPL-001", rules)
        self.assertIn("TPL-002", rules)

        out = self.dir / "template.fixed.docx"
        changed, target = template_fix(path, out=out)
        self.assertIn("Normal", changed)
        self.assertIn("Body Text", changed)
        self.assertTrue(target.exists())
        after = template_check(target)
        self.assertEqual(after, [])


class TemplateContractTest(unittest.TestCase):
    """TPL-005/006/007：页面设置、页脚页码、表格题注样式。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _copy_template(self, name: str = "template.docx") -> Path:
        path = self.dir / name
        shutil.copy2(TEMPLATE, path)
        return path

    @staticmethod
    def _drop_child(element, *tags) -> None:
        for tag in tags:
            node = element.find(qn(tag))
            if node is not None:
                element.remove(node)

    def test_repo_template_passes_new_rules(self):
        rules = {item.rule for item in template_check(TEMPLATE)}
        self.assertNotIn("TPL-005", rules)
        self.assertNotIn("TPL-006", rules)
        self.assertNotIn("TPL-007", rules)

    def test_non_a4_page_size_is_reported(self):
        path = self._copy_template()
        doc = Document(str(path))
        doc.sections[0].page_width = Mm(215.9)  # Letter
        doc.sections[0].page_height = Mm(279.4)
        doc.save(str(path))

        issues = [item for item in template_check(path) if item.rule == "TPL-005"]
        self.assertTrue(any("A4" in item.message for item in issues))

    def test_missing_margins_is_reported(self):
        path = self._copy_template()
        doc = Document(str(path))
        self._drop_child(doc.sections[0]._sectPr, "w:pgMar")
        doc.save(str(path))

        issues = [item for item in template_check(path) if item.rule == "TPL-005"]
        self.assertTrue(any("页边距" in item.message for item in issues))

    def test_inconsistent_sections_are_reported(self):
        path = self._copy_template()
        doc = Document(str(path))
        doc.add_section()
        doc.sections[1].left_margin = Mm(10)
        doc.save(str(path))

        issues = [item for item in template_check(path) if item.rule == "TPL-005"]
        self.assertTrue(any("不一致" in item.message for item in issues))

    def test_missing_footer_is_reported(self):
        path = self._copy_template()
        doc = Document(str(path))
        sect_pr = doc.sections[0]._sectPr
        for reference in sect_pr.findall(qn("w:footerReference")):
            sect_pr.remove(reference)
        doc.save(str(path))

        issues = [item for item in template_check(path) if item.rule == "TPL-006"]
        self.assertTrue(any("未定义页脚" in item.message for item in issues))

    def test_footer_without_page_field_is_reported(self):
        path = self._copy_template()
        doc = Document(str(path))
        for node in doc.sections[0].footer._element.iter(qn("w:fldSimple")):
            node.set(qn("w:instr"), " ")
        doc.save(str(path))

        issues = [item for item in template_check(path) if item.rule == "TPL-006"]
        self.assertTrue(any("PAGE" in item.message for item in issues))

    def test_caption_without_explicit_font_is_reported(self):
        path = self._copy_template()
        doc = Document(str(path))
        rpr = find_style(doc, "Caption").element.find(qn("w:rPr"))
        self._drop_child(rpr, "w:rFonts", "w:sz")
        doc.save(str(path))

        issues = [item for item in template_check(path) if item.rule == "TPL-007"]
        self.assertTrue(any("Caption" in item.message for item in issues))

    def test_template_fix_repairs_footer_and_caption(self):
        path = self._copy_template("broken.docx")
        doc = Document(str(path))
        sect_pr = doc.sections[0]._sectPr
        for reference in sect_pr.findall(qn("w:footerReference")):
            sect_pr.remove(reference)
        self._drop_child(find_style(doc, "Caption").element.find(qn("w:rPr")), "w:rFonts", "w:sz")
        doc.save(str(path))

        out = self.dir / "fixed.docx"
        changed, target = template_fix(path, out=out)
        self.assertIn("footer(PAGE)", changed)
        self.assertIn("Caption", changed)
        self.assertEqual(template_check(target), [])


if __name__ == "__main__":
    unittest.main()
