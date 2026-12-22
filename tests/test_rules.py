import unittest

from fidelitygate.engine import check_text, fix_text


def hits(text: str, rule: str):
    return [item for item in check_text(text) if item.rule == rule]


class SpaceRuleTest(unittest.TestCase):
    def test_detects_chinese_english(self):
        self.assertTrue(hits("使用Python开发", "ZH-001"))

    def test_ignores_numbers(self):
        self.assertFalse(hits("第3章 内容", "ZH-001"))

    def test_ignores_inline_code(self):
        self.assertFalse(hits("`使用Python`", "ZH-001"))

    def test_fix_inserts_space(self):
        self.assertEqual(fix_text("使用Python"), "使用 Python")


class QuoteRuleTest(unittest.TestCase):
    def test_detects_english_quotes_with_chinese(self):
        self.assertTrue(hits('他说"你好"。', "ZH-003"))

    def test_ignores_english_only(self):
        self.assertFalse(hits('say "hello"', "ZH-003"))

    def test_fix_converts_to_chinese_quotes(self):
        self.assertEqual(fix_text('他说"你好"。'), "他说“你好”。")


class TrailingSpaceTest(unittest.TestCase):
    def test_detects(self):
        self.assertTrue(hits("正文   \n", "ZH-004"))

    def test_fix_removes(self):
        self.assertEqual(fix_text("正文   \n"), "正文\n")


class HeadingBlankTest(unittest.TestCase):
    def test_detects_missing_blank_after(self):
        self.assertTrue(hits("# 标题\n正文", "ZH-005"))

    def test_ok_with_blank_line(self):
        self.assertFalse(hits("# 标题\n\n正文", "ZH-005"))

    def test_fix_inserts_blank_after(self):
        self.assertEqual(fix_text("# 标题\n正文\n"), "# 标题\n\n正文\n")

    def test_fix_inserts_blank_before(self):
        self.assertEqual(fix_text("正文\n# 标题\n"), "正文\n\n# 标题\n")

    def test_code_block_ignored(self):
        text = "```\n# 标题\n正文\n```\n"
        self.assertFalse(hits(text, "ZH-005"))


class CodeBlockTest(unittest.TestCase):
    def test_fenced_block_ignored(self):
        self.assertFalse(hits("```\n使用Python\n```\n", "ZH-001"))


class PunctuationRuleTest(unittest.TestCase):
    def test_detects_chinese_comma(self):
        self.assertTrue(hits("使用中文,然后继续", "ZH-002"))

    def test_fix_converts_to_fullwidth(self):
        self.assertEqual(fix_text("使用中文,然后继续"), "使用中文，然后继续")

    def test_ignores_english(self):
        self.assertFalse(hits("hello, world", "ZH-002"))

    def test_ignores_decimal(self):
        self.assertFalse(hits("版本 3.14 发布", "ZH-002"))

    def test_ignores_url(self):
        self.assertFalse(hits("见 https://example.com/a,b", "ZH-002"))


class IdempotentTest(unittest.TestCase):
    def test_fix_twice_same(self):
        text = '使用Python,他说"你好"。\n# 标题\n正文   \n'
        once = fix_text(text)
        self.assertEqual(fix_text(once), once)


if __name__ == "__main__":
    unittest.main()
