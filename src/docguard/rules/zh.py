from __future__ import annotations

import re

from ..model import Edit, Issue
from .base import Rule, is_cjk, mask_code, pos_to_line_col

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
LETTER_RE = re.compile(r"[A-Za-z]")
QUOTE_RE = re.compile(r'"([^"\n]{1,200})"')
TRAILING_RE = re.compile(r"[ \t]+$")
HEADING_RE = re.compile(r"^(#{1,6})\s+\S")


def _lines_with_offset(text: str):
    offset = 0
    for line in text.splitlines(keepends=True):
        yield offset, line
        offset += len(line)


class ZhSpaceRule(Rule):
    """ZH-001：汉字与英文字母之间缺少空格。"""

    id = "ZH-001"
    description = "中英文之间缺少空格"
    fixable = True

    def _boundaries(self, masked: str):
        for i in range(len(masked) - 1):
            a, b = masked[i], masked[i + 1]
            if (CJK_RE.match(a) and LETTER_RE.match(b)) or (
                LETTER_RE.match(a) and CJK_RE.match(b)
            ):
                yield i

    def check(self, text: str) -> list[Issue]:
        masked = mask_code(text)
        issues = []
        for i in self._boundaries(masked):
            line, column = pos_to_line_col(text, i)
            issues.append(
                Issue(
                    rule=self.id,
                    line=line,
                    column=column,
                    message="中英文之间建议加空格",
                    fixable=True,
                    suggestion="在汉字与英文之间插入一个空格",
                )
            )
        return issues

    def fix(self, text: str) -> list[Edit]:
        masked = mask_code(text)
        return [
            Edit(start=i + 1, end=i + 1, replacement=" ", rule=self.id)
            for i in self._boundaries(masked)
        ]


class ZhQuoteRule(Rule):
    """ZH-003：中文内容里用了英文直引号。"""

    id = "ZH-003"
    description = "中文内容使用英文引号"
    fixable = True

    def check(self, text: str) -> list[Issue]:
        masked = mask_code(text)
        issues = []
        for match in QUOTE_RE.finditer(masked):
            if not CJK_RE.search(match.group(1)):
                continue
            line, column = pos_to_line_col(text, match.start())
            issues.append(
                Issue(
                    rule=self.id,
                    line=line,
                    column=column,
                    message="中文内容建议使用中文引号“”",
                    fixable=True,
                    suggestion=match.group(0),
                )
            )
        return issues

    def fix(self, text: str) -> list[Edit]:
        masked = mask_code(text)
        edits = []
        for match in QUOTE_RE.finditer(masked):
            if not CJK_RE.search(match.group(1)):
                continue
            edits.append(
                Edit(
                    start=match.start(),
                    end=match.start() + 1,
                    replacement="“",
                    rule=self.id,
                )
            )
            edits.append(
                Edit(
                    start=match.end() - 1,
                    end=match.end(),
                    replacement="”",
                    rule=self.id,
                )
            )
        return edits


class ZhTrailingSpaceRule(Rule):
    """ZH-004：行尾多余空格。"""

    id = "ZH-004"
    description = "行尾多余空格"
    fixable = True

    def check(self, text: str) -> list[Issue]:
        issues = []
        for offset, line in _lines_with_offset(text):
            body = line.rstrip("\r\n")
            match = TRAILING_RE.search(body)
            if not match:
                continue
            line_no, column = pos_to_line_col(text, offset + match.start())
            issues.append(
                Issue(
                    rule=self.id,
                    line=line_no,
                    column=column,
                    message="行尾有多余空格",
                    fixable=True,
                )
            )
        return issues

    def fix(self, text: str) -> list[Edit]:
        edits = []
        for offset, line in _lines_with_offset(text):
            body = line.rstrip("\r\n")
            match = TRAILING_RE.search(body)
            if match:
                edits.append(
                    Edit(
                        start=offset + match.start(),
                        end=offset + len(body),
                        replacement="",
                        rule=self.id,
                    )
                )
        return edits


class ZhHeadingBlankRule(Rule):
    """ZH-005：标题前后缺少空行。"""

    id = "ZH-005"
    description = "标题前后缺少空行"
    fixable = True

    def check(self, text: str) -> list[Issue]:
        lines = mask_code(text).splitlines()
        issues = []
        for index, line in enumerate(lines):
            if not HEADING_RE.match(line):
                continue
            if index > 0:
                prev = lines[index - 1]
                if prev.strip() != "" and not HEADING_RE.match(prev):
                    issues.append(
                        Issue(
                            rule=self.id,
                            line=index + 1,
                            column=1,
                            message="标题前建议空一行",
                            fixable=True,
                        )
                    )
            if index + 1 < len(lines):
                nxt = lines[index + 1]
                if nxt.strip() != "" and not HEADING_RE.match(nxt):
                    issues.append(
                        Issue(
                            rule=self.id,
                            line=index + 1,
                            column=1,
                            message="标题后建议空一行",
                            fixable=True,
                        )
                    )
        return issues

    def fix(self, text: str) -> list[Edit]:
        masked_lines = mask_code(text).splitlines(keepends=True)
        lines = text.splitlines(keepends=True)
        offsets = []
        offset = 0
        for line in lines:
            offsets.append(offset)
            offset += len(line)

        edits = []
        for index, line in enumerate(lines):
            if not HEADING_RE.match(masked_lines[index]):
                continue
            start = offsets[index]
            if index > 0:
                prev = masked_lines[index - 1]
                if prev.strip() != "" and not HEADING_RE.match(prev):
                    edits.append(Edit(start=start, end=start, replacement="\n", rule=self.id))
            if index + 1 < len(lines):
                nxt = masked_lines[index + 1]
                if nxt.strip() != "" and not HEADING_RE.match(nxt):
                    end = start + len(line)
                    edits.append(Edit(start=end, end=end, replacement="\n", rule=self.id))
        return edits


ASCII_TO_FULLWIDTH = {",": "，", ".": "。", ";": "；", ":": "：", "!": "！", "?": "？"}


class ZhPunctuationRule(Rule):
    """ZH-002：中文语境下使用半角标点。"""

    id = "ZH-002"
    description = "全角/半角标点混用"
    fixable = True

    @staticmethod
    def _neighbor(line: str, pos: int, step: int) -> str:
        index = pos + step
        while 0 <= index < len(line):
            if line[index] not in " \t":
                return line[index]
            index += step
        return ""

    def _should_flag(self, line: str, pos: int) -> bool:
        char = line[pos]
        left = self._neighbor(line, pos, -1)
        right = self._neighbor(line, pos, 1)
        if not (is_cjk(left) or is_cjk(right)):
            return False
        # 纯英文 token（如 a,b 或 e.g.）不处理
        if left.isascii() and left.isalnum() and right.isascii() and right.isalnum():
            return False
        # 小数、时间、数量范围
        if char in ".:" and left.isdigit() and right.isdigit():
            return False
        # 省略号
        return not (char == "." and (left == "." or right == "."))

    def check(self, text: str) -> list[Issue]:
        issues = []
        for index, line in enumerate(mask_code(text).splitlines(), start=1):
            for pos, char in enumerate(line):
                if char not in ASCII_TO_FULLWIDTH or not self._should_flag(line, pos):
                    continue
                issues.append(
                    Issue(
                        rule=self.id,
                        line=index,
                        column=pos + 1,
                        message=f"中文语境下建议使用全角标点 {ASCII_TO_FULLWIDTH[char]}",
                        fixable=True,
                    )
                )
        return issues

    def fix(self, text: str) -> list[Edit]:
        edits = []
        offset = 0
        for line in mask_code(text).splitlines(keepends=True):
            body = line.rstrip("\r\n")
            for pos, char in enumerate(body):
                if char in ASCII_TO_FULLWIDTH and self._should_flag(body, pos):
                    edits.append(
                        Edit(
                            start=offset + pos,
                            end=offset + pos + 1,
                            replacement=ASCII_TO_FULLWIDTH[char],
                            rule=self.id,
                        )
                    )
            offset += len(line)
        return edits


RULES = [
    ZhSpaceRule(),
    ZhPunctuationRule(),
    ZhQuoteRule(),
    ZhTrailingSpaceRule(),
    ZhHeadingBlankRule(),
]
