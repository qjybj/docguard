import unittest

from fidelitygate.model import Issue
from fidelitygate.report import format_issues


class ReportTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(format_issues([]), "没有发现问题。")

    def test_formats_issue(self):
        text = format_issues([Issue("ZH-001", 4, 2, "缺空格")])
        self.assertIn("共 1 个问题", text)
        self.assertIn("ZH-001", text)
        self.assertIn("4:2", text)


if __name__ == "__main__":
    unittest.main()
