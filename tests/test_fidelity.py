import shutil
import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from fidelitygate.repair import build_repair_plan
from fidelitygate.template import template_check, template_fix
from fidelitygate.verify import Expectation, verify_docx

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "reference.docx"
EXPECT = Expectation(line_spacing=None, require_toc=False)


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


if __name__ == "__main__":
    unittest.main()
