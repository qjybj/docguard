import json
import tempfile
import unittest
from pathlib import Path

from fidelitygate.cli import main
from fidelitygate.fix import apply_fixes


class ApplyFixesTest(unittest.TestCase):
    def test_inserts_space(self):
        fixed, changes = apply_fixes("使用Python")
        self.assertEqual(fixed, "使用 Python")
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].rule, "ZH-001")

    def test_removes_trailing_space(self):
        fixed, changes = apply_fixes("正文   \n")
        self.assertEqual(fixed, "正文\n")
        self.assertEqual(changes[0].rule, "ZH-004")

    def test_idempotent(self):
        once, _ = apply_fixes("使用Python  \n")
        twice, second_changes = apply_fixes(once)
        self.assertEqual(once, twice)
        self.assertFalse([c for c in second_changes if c.rule in {"ZH-001", "ZH-004"}])


class FixCliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.src = self.dir / "报告.md"
        self.src.write_text("使用Python  \n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_writes_outputs(self):
        code = main(["fix", str(self.src), "-o", str(self.dir / "out")])
        self.assertEqual(code, 0)
        out = self.dir / "out"
        self.assertTrue((out / "报告.fixed.md").exists())
        data = json.loads((out / "报告.changes.json").read_text(encoding="utf-8"))
        self.assertEqual(data["count"], len(data["changes"]))
        self.assertGreaterEqual(data["count"], 2)
        html = (out / "报告.diff.html").read_text(encoding="utf-8")
        self.assertIn("html", html.lower())

    def test_apply_creates_backup(self):
        code = main(["fix", str(self.src), "-o", str(self.dir / "out"), "--apply"])
        self.assertEqual(code, 0)
        self.assertTrue((self.dir / "报告.md.bak").exists())
        self.assertEqual(self.src.read_text(encoding="utf-8"), "使用 Python\n")


if __name__ == "__main__":
    unittest.main()
