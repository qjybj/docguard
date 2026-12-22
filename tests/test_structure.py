import unittest

from fidelitygate.engine import check_text


def hits(text: str, rule: str):
    return [item for item in check_text(text) if item.rule == rule]


class HeadingLevelTest(unittest.TestCase):
    def test_detects_jump(self):
        self.assertTrue(hits("# 一级\n\n### 三级\n", "ST-001"))

    def test_continuous_ok(self):
        self.assertFalse(hits("# 一级\n\n## 二级\n\n### 三级\n", "ST-001"))

    def test_first_heading_not_level_one(self):
        self.assertTrue(hits("## 二级\n", "ST-001"))

    def test_code_block_ignored(self):
        self.assertFalse(hits("```\n# 一级\n### 三级\n```\n", "ST-001"))


class CaptionNumberTest(unittest.TestCase):
    def test_gap(self):
        text = "图 1-1 A\n\n图 1-2 B\n\n图 1-4 C\n"
        self.assertTrue(hits(text, "ST-002"))

    def test_duplicate(self):
        text = "图 1-1 A\n\n图 1-1 B\n"
        self.assertTrue(hits(text, "ST-002"))

    def test_continuous_ok(self):
        text = "图 1-1 A\n\n图 1-2 B\n\n图 1-3 C\n"
        self.assertFalse(hits(text, "ST-002"))

    def test_table_numbering(self):
        text = "表 1-1 A\n\n表 1-3 B\n"
        self.assertTrue(hits(text, "ST-002"))


class CaptionReferenceTest(unittest.TestCase):
    def test_missing_caption(self):
        text = "图 1-1 A\n\n见图 2。\n"
        self.assertTrue(hits(text, "ST-003"))

    def test_existing_caption(self):
        text = "图 1-1 A\n\n见图 1-1。\n"
        self.assertFalse(hits(text, "ST-003"))


class AbstractTest(unittest.TestCase):
    def test_present(self):
        text = "# 摘要\n\n内容\n\n关键词：测试\n"
        self.assertFalse(hits(text, "ST-005"))

    def test_missing(self):
        text = "# 标题\n\n正文\n"
        self.assertEqual(len(hits(text, "ST-005")), 2)

    def test_heading_form(self):
        text = "## 摘要\n\n内容\n\n## 关键词\n\n测试\n"
        self.assertFalse(hits(text, "ST-005"))


class ReferenceFormatTest(unittest.TestCase):
    def test_missing_section(self):
        self.assertTrue(hits("# 标题\n\n正文\n", "ST-004"))

    def test_valid(self):
        text = "# 标题\n\n正文[1]。\n\n## 参考文献\n\n[1] 张三. 标题[J]. 期刊, 2023.\n"
        self.assertFalse(hits(text, "ST-004"))

    def test_number_gap(self):
        text = "## 参考文献\n\n[1] 张三. 标题[J]. 期刊, 2023.\n[3] 李四. 标题[M]. 出版社, 2022.\n"
        self.assertTrue(hits(text, "ST-004"))

    def test_missing_type_mark(self):
        text = "## 参考文献\n\n[1] 张三. 标题. 期刊, 2023.\n"
        self.assertTrue(hits(text, "ST-004"))

    def test_missing_year(self):
        text = "## 参考文献\n\n[1] 张三. 标题[J]. 期刊.\n"
        self.assertTrue(hits(text, "ST-004"))

    def test_citation_not_found(self):
        text = "正文[2]。\n\n## 参考文献\n\n[1] 张三. 标题[J]. 期刊, 2023.\n"
        self.assertTrue(hits(text, "ST-004"))

    def test_start_not_one(self):
        text = "## 参考文献\n\n[2] 张三. 标题[J]. 期刊, 2023.\n"
        self.assertTrue(hits(text, "ST-004"))


if __name__ == "__main__":
    unittest.main()
