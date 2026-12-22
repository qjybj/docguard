import json
import shutil
import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from fidelitygate.repair import build_repair_plan
from fidelitygate.verify import Expectation

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "reference.docx"
EXPECT = Expectation(line_spacing=None, require_toc=False)
EXPECT_WITH_TOC = Expectation(line_spacing=None, require_toc=True)


def _strip_font_attrs(style) -> None:
    rfonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        key = qn("w:" + attr)
        if key in rfonts.attrib:
            del rfonts.attrib[key]


def make_theme_font_doc(path: Path, styles: tuple[str, ...]) -> None:
    """把指定样式的字体改成“主题字体残留”，使字体值只能通过主题修改。"""
    shutil.copy2(TEMPLATE, path)
    doc = Document(str(path))
    for name in styles:
        style = doc.styles[name]
        _strip_font_attrs(style)
        style.element.get_or_add_rPr().get_or_add_rFonts().set(
            qn("w:eastAsiaTheme"), "minorEastAsia"
        )
        doc.add_paragraph("正文内容", style=name)
    doc.save(str(path))


def make_mixed_bad_doc(path: Path) -> None:
    """同时构造模板样式问题、run 级直接格式问题和缺失目录。"""
    shutil.copy2(TEMPLATE, path)
    doc = Document(str(path))
    doc.styles["Body Text"].font.size = Pt(11)
    doc.add_paragraph("正文一", style="Body Text")
    doc.add_paragraph("正文二", style="Body Text")
    run = doc.add_paragraph().add_run("带直接格式的一行")
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Arial")
    doc.save(str(path))


class RepairPlanCoverageTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_theme_action_covers_multiple_root_cause_groups(self):
        path = self.dir / "theme.docx"
        make_theme_font_doc(path, ("Normal", "Body Text", "First Paragraph"))
        plan = build_repair_plan(path, EXPECT)

        # 三个样式各自构成一个根因组；主题动作一次覆盖全部三组
        self.assertEqual(len(plan["findings"]), 3)
        self.assertEqual(plan["root_causes"], 1)
        action = plan["actions"][0]
        self.assertEqual(action["layer"], "reference_template")
        self.assertEqual(action["target"], "theme:minorEastAsia")
        self.assertEqual(action["covered_findings"], ["F1", "F2", "F3"])
        self.assertEqual(action["cost"], 3.0)
        self.assertLess(plan["root_causes"], len(plan["findings"]))

    def test_theme_action_loses_when_style_actions_are_cheaper(self):
        path = self.dir / "two-theme-styles.docx"
        make_theme_font_doc(path, ("Normal", "Body Text"))
        plan = build_repair_plan(path, EXPECT)

        # 只有两个根因组时，逐个改样式（1+1）比动主题（3）更划算
        self.assertEqual(plan["root_causes"], 2)
        self.assertEqual(plan["total_cost"], 2.0)
        self.assertTrue(all(not item["target"].startswith("theme:") for item in plan["actions"]))
        for item in plan["actions"]:
            self.assertEqual(item["cost"], 1.0)
            self.assertEqual(len(item["covered_findings"]), 1)

    def test_every_finding_is_covered_exactly_once(self):
        path = self.dir / "mixed.docx"
        make_mixed_bad_doc(path)
        plan = build_repair_plan(path, EXPECT_WITH_TOC)

        all_ids = [item["id"] for item in plan["findings"]]
        self.assertEqual(plan["uncovered_findings"], [])
        self.assertEqual(plan["covered_findings"], all_ids)
        covered = [fid for item in plan["actions"] for fid in item["covered_findings"]]
        self.assertEqual(sorted(covered), sorted(all_ids))

    def test_plan_is_deterministic(self):
        path = self.dir / "mixed.docx"
        make_mixed_bad_doc(path)
        first = build_repair_plan(path, EXPECT_WITH_TOC)
        second = build_repair_plan(path, EXPECT_WITH_TOC)
        self.assertEqual(
            json.dumps(first, ensure_ascii=False, sort_keys=True),
            json.dumps(second, ensure_ascii=False, sort_keys=True),
        )

    def test_legacy_plan_fields_are_preserved(self):
        path = self.dir / "mixed.docx"
        make_mixed_bad_doc(path)
        plan = build_repair_plan(path, EXPECT_WITH_TOC)

        for key in ("source", "expected", "total_paragraph_issues", "root_causes", "actions", "note"):
            self.assertIn(key, plan)
        for key in (
            "id",
            "layer",
            "target",
            "prop",
            "expected",
            "theme_attr",
            "fixes",
            "rules",
            "action",
            "cost",
            "covered_findings",
        ):
            self.assertIn(key, plan["actions"][0])
        self.assertEqual(sum(item["fixes"] for item in plan["actions"]), plan["total_paragraph_issues"])

    def test_cost_model_prefers_template_layer(self):
        path = self.dir / "mixed.docx"
        make_mixed_bad_doc(path)
        plan = build_repair_plan(path, EXPECT_WITH_TOC)
        model = plan["cost_model"]

        self.assertLess(model["layer_base"]["reference_template"], model["layer_base"]["output"])
        self.assertLess(model["layer_base"]["source"], model["layer_base"]["output"])

        by_prop = {item["prop"]: item for item in plan["actions"]}
        # 模板样式问题走模板层，成本 1
        self.assertEqual(by_prop["font_size"]["layer"], "reference_template")
        self.assertEqual(by_prop["font_size"]["cost"], 1.0)
        # run 级直接格式只能在成品兜底，成本按段落数累加
        self.assertEqual(by_prop["font"]["layer"], "output")
        self.assertEqual(by_prop["font"]["cost"], 4.0 + by_prop["font"]["fixes"])


if __name__ == "__main__":
    unittest.main()
