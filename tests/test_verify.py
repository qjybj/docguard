import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from fidelitygate.verify import Expectation, verify_docx


def make_docx(tmp: Path, body_font="宋体", body_size=12.0, heading_font="黑体") -> Path:
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = body_font
    normal.font.size = Pt(body_size)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), body_font)

    heading = doc.styles["Heading 1"]
    heading.font.name = heading_font
    heading.font.size = Pt(16)
    heading.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), heading_font)

    doc.add_heading("标题", level=1)
    doc.add_paragraph("正文内容")
    path = tmp / "sample.docx"
    doc.save(str(path))
    return path


class VerifyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.expect = Expectation(line_spacing=None, require_toc=False)

    def tearDown(self):
        self._tmp.cleanup()

    def test_pass(self):
        path = make_docx(self.dir)
        self.assertEqual(verify_docx(path, self.expect), [])

    def test_wrong_body_font(self):
        path = make_docx(self.dir, body_font="Calibri")
        rules = [item.rule for item in verify_docx(path, self.expect)]
        self.assertIn("CV-001", rules)

    def test_wrong_body_size(self):
        path = make_docx(self.dir, body_size=10.5)
        rules = [item.rule for item in verify_docx(path, self.expect)]
        self.assertIn("CV-002", rules)

    def test_wrong_heading(self):
        path = make_docx(self.dir, heading_font="宋体")
        rules = [item.rule for item in verify_docx(path, self.expect)]
        self.assertIn("CV-004", rules)

    def test_missing_toc(self):
        path = make_docx(self.dir)
        rules = [item.rule for item in verify_docx(path, Expectation(line_spacing=None))]
        self.assertIn("CV-005", rules)


if __name__ == "__main__":
    unittest.main()
