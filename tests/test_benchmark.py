import json
import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from fidelitygate.benchmark import (
    PROBE_IDS,
    UNCOVERED_DIMENSIONS,
    BenchmarkOptions,
    aggregate_cells,
    build_variants,
    compare_with_baseline,
    evaluate_measure,
    extract_contract,
    measure_docx,
    run_benchmark,
)
from fidelitygate.benchmark.oracle import compare_word_oracle
from fidelitygate.benchmark.report import (
    build_baseline,
    load_baseline,
    write_baseline,
    write_reports,
)
from fidelitygate.benchmark.variants import VARIANTS
from fidelitygate.pandoc import find_pandoc

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "reference.docx"
REQUIRED_VARIANTS = {
    "default",
    "explicit-font",
    "theme-residue",
    "body-deviation",
    "missing-style",
    "style-chain",
}


class VariantTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls._tmp.name)
        cls.contract = extract_contract(TEMPLATE)
        cls.variants = build_variants(TEMPLATE, cls.dir)
        cls.by_id = {item.spec.id: item for item in cls.variants}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_at_least_six_required_variants(self):
        self.assertGreaterEqual(len(VARIANTS), 6)
        self.assertTrue(REQUIRED_VARIANTS <= {spec.id for spec in VARIANTS})
        self.assertEqual(set(self.by_id), {spec.id for spec in VARIANTS})

    def test_every_variant_is_a_readable_docx(self):
        for item in self.variants:
            self.assertTrue(item.path.is_file(), item.spec.id)
            Document(str(item.path))

    def test_contract_extracted_from_template(self):
        self.assertEqual(self.contract["normal.font"], "宋体")
        self.assertEqual(self.contract["normal.size"], 12.0)
        self.assertEqual(self.contract["body_text.size"], 12.0)
        self.assertEqual(self.contract["body_text.spacing"], 1.5)
        self.assertEqual(self.contract["heading_1.font"], "黑体")
        self.assertEqual(self.contract["heading_1.size"], 16.0)
        self.assertEqual(self.contract["verbatim_char.font"], "Consolas")
        self.assertEqual(self.contract["verbatim_char.size"], 11.0)
        self.assertTrue(self.contract["toc.present"])
        self.assertEqual(len(PROBE_IDS), 24)

    def _failures(self, variant_id: str) -> list[str]:
        measure = measure_docx(self.by_id[variant_id].path)
        cells = evaluate_measure(measure, self.contract)
        return sorted(
            probe
            for probe, cell in cells.items()
            if cell["status"] == "fail" and probe != "toc.present"
        )

    def test_each_variant_breaks_exactly_the_predicted_probes(self):
        for item in self.variants:
            with self.subTest(variant=item.spec.id):
                self.assertEqual(self._failures(item.spec.id), sorted(item.spec.expected_failures))

    def test_default_variant_matches_contract(self):
        self.assertEqual(self._failures("default"), [])

    def test_explicit_font_comes_from_doc_defaults(self):
        doc = Document(str(self.by_id["explicit-font"].path))
        body = next(style for style in doc.styles if style.name == "Body Text")
        self.assertIsNone(body.element.find(qn("w:rPr")).find(qn("w:rFonts")))
        fonts = measure_docx(self.by_id["explicit-font"].path)["styles"]["Body Text"]["fonts"]
        self.assertEqual(fonts["eastAsia"]["value"], "宋体")
        self.assertEqual(fonts["eastAsia"]["source_style"], "docDefaults")

    def test_theme_residue_keeps_theme_attributes(self):
        doc = Document(str(self.by_id["theme-residue"].path))
        normal = next(style for style in doc.styles if style.name == "Normal")
        rfonts = normal.element.find(qn("w:rPr")).find(qn("w:rFonts"))
        self.assertEqual(rfonts.get(qn("w:eastAsiaTheme")), "minorEastAsia")
        self.assertIsNone(rfonts.get(qn("w:eastAsia")))

    def test_missing_style_removes_styles(self):
        doc = Document(str(self.by_id["missing-style"].path))
        names = {style.name for style in doc.styles}
        for name in ("Body Text", "First Paragraph", "Heading 1", "Table Caption"):
            self.assertNotIn(name, names)

    def test_style_chain_inherits_size(self):
        doc = Document(str(self.by_id["style-chain"].path))
        body = next(style for style in doc.styles if style.name == "Body Text")
        self.assertEqual(body.base_style.name, "Body Chain Base")
        self.assertIn("body_text.size", self._failures("style-chain"))


class MatrixAndBaselineTest(unittest.TestCase):
    def _result(self) -> dict:
        matrix = {
            "default": {probe: {"status": "pass"} for probe in ("a", "b")},
            "theme-residue": {"a": {"status": "fail"}, "b": {"status": "pass"}},
        }
        return {
            "benchmark": "style-fidelity",
            "generated_at": "2026-12-23T00:00:00+08:00",
            "environment": {"python": "3.12", "platform": "test", "git_commit": "abc1234"},
            "contract": {"source": "templates/reference.docx", "probes": {"a": 1, "b": 2}},
            "probes": [
                {"id": "a", "expected": 1},
                {"id": "b", "expected": 2},
            ],
            "samples": [{"id": "01-body", "sha256": "0" * 64}],
            "variants": [
                {"id": "default", "title": "默认", "description": "d", "expected_failures": []}
            ],
            "pandoc_versions": [
                {
                    "version": "3.13",
                    "reported_version": "3.13",
                    "matrix": matrix,
                    "summary": {"pass": 3, "fail": 1, "na": 0, "cells": 4, "pass_rate": 0.75},
                }
            ],
            "oracle": {"status": "not_run"},
            "uncovered_dimensions": UNCOVERED_DIMENSIONS,
        }

    def test_aggregate_failure_wins(self):
        cells = [
            {"normal.font": {"status": "pass"}, "body_text.size": {"status": "pass"}},
            {"normal.font": {"status": "fail"}, "body_text.size": {"status": "pass"}},
        ]
        matrix = aggregate_cells(cells)
        self.assertEqual(matrix["normal.font"]["status"], "fail")
        self.assertEqual(matrix["body_text.size"]["status"], "pass")

    def test_aggregate_empty_is_na(self):
        self.assertEqual(aggregate_cells([])["normal.font"]["status"], "n/a")

    def test_compare_detects_regression(self):
        result = self._result()
        baseline = build_baseline(result, min_pass_rate=0.5)
        baseline["pandoc_versions"]["3.13"]["cells"]["default|a"] = "pass"
        baseline["pandoc_versions"]["3.13"]["cells"]["theme-residue|a"] = "pass"
        comparison = compare_with_baseline(result, baseline)
        self.assertEqual(comparison["status"], "regression")
        self.assertEqual(
            {entry["key"] for entry in comparison["regressions"]}, {"theme-residue|a"}
        )

    def test_compare_reports_ok_for_same_matrix(self):
        result = self._result()
        baseline = build_baseline(result, min_pass_rate=0.5)
        comparison = compare_with_baseline(result, baseline)
        self.assertEqual(comparison["status"], "ok")
        self.assertEqual(comparison["regressions"], [])

    def test_threshold_breach_fails_check(self):
        result = self._result()
        baseline = build_baseline(result, min_pass_rate=0.9)
        baseline["thresholds"]["required_variants"] = ["default"]
        result["pandoc_versions"][0]["summary"]["pass_rate"] = 0.75
        comparison = compare_with_baseline(result, baseline)
        self.assertEqual(comparison["status"], "regression")
        self.assertTrue(
            any(item["type"] == "min_pass_rate" for item in comparison["threshold_breaches"])
        )

    def test_compare_no_baseline(self):
        comparison = compare_with_baseline(self._result(), None)
        self.assertEqual(comparison["status"], "no_baseline")

    def test_baseline_roundtrip(self):
        result = self._result()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "baseline.json"
            write_baseline(path, build_baseline(result, min_pass_rate=0.5))
            loaded = load_baseline(path)
        self.assertEqual(loaded["benchmark"], "style-fidelity")
        self.assertEqual(loaded["pandoc_versions"]["3.13"]["cells"]["theme-residue|a"], "fail")
        self.assertEqual(loaded["thresholds"]["max_regressions"], 0)

    def test_reports_written(self):
        result = self._result()
        result["baseline"] = {"status": "ok"}
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_reports(result, Path(tmp))
            payload = json.loads(paths["json"].read_text(encoding="utf-8"))
            markup = paths["html"].read_text(encoding="utf-8")
        self.assertEqual(payload["benchmark"], "style-fidelity")
        self.assertIn("theme-residue", markup)
        self.assertIn("default", markup)
        self.assertIn("style-fidelity", markup)

    def test_oracle_compare_matches_and_detects_size_mismatch(self):
        measured = {
            "doc": {
                "styles": {
                    "Normal": {
                        "present": True,
                        "fonts": {
                            "ascii": {"value": "宋体"},
                            "eastAsia": {"value": "宋体"},
                        },
                        "size": {"value": 12.0},
                    }
                }
            }
        }
        word = {"doc": {"Normal": {"font": "宋体", "east_asia": "宋体", "size": 12}}}
        comparison = compare_word_oracle(measured, word)
        self.assertEqual(comparison["mismatches"], [])
        self.assertEqual(comparison["summary"]["matched"], 3)

        word["doc"]["Normal"]["size"] = 11
        comparison = compare_word_oracle(measured, word)
        self.assertTrue(any(item["prop"] == "size" for item in comparison["mismatches"]))

    def test_oracle_missing_builtin_style_is_note_not_mismatch(self):
        measured = {"doc": {"styles": {"Body Text": {"present": False}}}}
        word = {"doc": {"Body Text": {"font": "宋体", "east_asia": "宋体", "size": 12}}}
        comparison = compare_word_oracle(measured, word)
        self.assertEqual(comparison["mismatches"], [])
        self.assertTrue(any("内置样式" in item["note"] for item in comparison["notes"]))

    def test_uncovered_dimensions_are_documented(self):
        text = "\n".join(UNCOVERED_DIMENSIONS)
        self.assertIn("run 级", text)
        self.assertIn("页眉", text)
        self.assertIn("渲染", text)


@unittest.skipUnless(find_pandoc(), "需要本机 pandoc 才能运行转换基准")
class BenchmarkIntegrationTest(unittest.TestCase):
    def test_minimal_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            options = BenchmarkOptions(
                root=ROOT,
                out=base / "out",
                baseline=base / "baseline.json",
                oracle="none",
                variants=["default", "theme-residue"],
                samples=["01-body"],
            )
            result = run_benchmark(options)
            report = json.loads((base / "out" / "report.json").read_text(encoding="utf-8"))
        self.assertTrue(result["pandoc_versions"])
        item = result["pandoc_versions"][0]
        self.assertEqual(item["matrix"]["default"]["body_text.size"]["status"], "pass")
        self.assertEqual(item["matrix"]["theme-residue"]["normal.font"]["status"], "fail")
        self.assertTrue(item["variant_summary"]["default"]["predictions_match"])
        self.assertTrue(item["variant_summary"]["theme-residue"]["predictions_match"])
        self.assertEqual(report["benchmark"], "style-fidelity")


if __name__ == "__main__":
    unittest.main()
