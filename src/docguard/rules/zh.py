from __future__ import annotations

import re
from typing import List

from ..model import Edit, Issue
from .base import Rule, mask_code, pos_to_line_col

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

    def check(self, text: str) -> List[Issue]:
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

    def fix(self, text: str) -> List[Edit]:
        masked = mask_code(text)
        return [
            Edit(start=i + 1, end=i + 1, replacement=" ", rule=self.id)
            for i in self._boundaries(masked)
        ]


class ZhQuoteRule(Rule):
    """ZH-003：中文内容里用了英文直引号。"""

    id = "ZH-003"
    description = "中文内容使用英文引号"
    fixable = False

    def check(self, text: str) -> List[Issue]:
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
                    suggestion=match.group(0),
                )
            )
        return issues


class ZhTrailingSpaceRule(Rule):
    """ZH-004：行尾多余空格。"""

    id = "ZH-004"
    description = "行尾多余空格"
    fixable = True

    def check(self, text: str) -> List[Issue]:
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

    def fix(self, text: str) -> List[Edit]:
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
    fixable = False

    def check(self, text: str) -> List[Issue]:
        lines = text.splitlines()
        issues = []
        for index, line in enumerate(lines):
            if not HEADING_RE.match(line):
                continue
            if index > 0 and lines[index - 1].strip() != "":
                issues.append(
                    Issue(
                        rule=self.id,
                        line=index + 1,
                        column=1,
                        message="标题前建议空一行",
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
                        )
                    )
        return issues


RULES = [
    ZhSpaceRule(),
    ZhQuoteRule(),
    ZhTrailingSpaceRule(),
    ZhHeadingBlankRule(),
]
