"""结构规则（L2）：只检测、给建议，不自动修改。"""

from __future__ import annotations

import re
from itertools import pairwise

from ..model import Issue
from .base import Rule, mask_code

HEADING_RE = re.compile(r"^(#{1,6})\s+\S")
CAPTION_RE = re.compile(r"^\s*(图|表)\s*([0-9]+(?:[-－—.][0-9]+)?)")
REFERENCE_RE = re.compile(r"(图|表)\s*([0-9]+(?:[-－—.][0-9]+)?)")
ABSTRACT_RE = re.compile(r"^\s*(?:#{1,6}\s*)?摘\s*要")
KEYWORD_RE = re.compile(r"^\s*(?:#{1,6}\s*)?(?:关键词|关键字)")


def _normalize(number: str) -> str:
    return re.sub(r"[-－—.]", "-", number)


def _masked_lines(text: str) -> list[str]:
    return mask_code(text).splitlines()


class HeadingLevelRule(Rule):
    """ST-001：标题层级跳跃。"""

    id = "ST-001"
    description = "标题层级跳跃"
    fixable = False

    def check(self, text: str) -> list[Issue]:
        issues = []
        previous = 0
        for index, line in enumerate(_masked_lines(text), start=1):
            match = HEADING_RE.match(line)
            if not match:
                continue
            level = len(match.group(1))
            if previous == 0 and level > 1:
                issues.append(
                    Issue(
                        rule=self.id,
                        line=index,
                        column=1,
                        message=f"文档第一个标题是 {level} 级，建议从 1 级开始",
                    )
                )
            elif previous and level > previous + 1:
                issues.append(
                    Issue(
                        rule=self.id,
                        line=index,
                        column=1,
                        message=f"标题层级从 {previous} 跳到 {level}，建议补一级",
                    )
                )
            previous = level
        return issues


def _captions(text: str) -> list[tuple[str, str, int]]:
    result = []
    for index, line in enumerate(_masked_lines(text), start=1):
        match = CAPTION_RE.match(line)
        if match:
            result.append((match.group(1), _normalize(match.group(2)), index))
    return result


def _split(number: str) -> tuple[str, int]:
    if "-" in number:
        chapter, seq = number.split("-", 1)
        return chapter, int(seq)
    return "0", int(number)


class CaptionNumberRule(Rule):
    """ST-002：图表编号不连续或重复。"""

    id = "ST-002"
    description = "图表编号不连续"
    fixable = False

    def check(self, text: str) -> list[Issue]:
        issues = []
        for kind in ("图", "表"):
            entries = [item for item in _captions(text) if item[0] == kind]
            if not entries:
                continue
            seen: dict[str, int] = {}
            groups: dict[str, list[tuple[int, int]]] = {}
            for _, number, line in entries:
                if number in seen:
                    issues.append(
                        Issue(
                            rule=self.id,
                            line=line,
                            column=1,
                            message=f"{kind} {number} 编号重复（首次出现在第 {seen[number]} 行）",
                        )
                    )
                    continue
                seen[number] = line
                chapter, seq = _split(number)
                groups.setdefault(chapter, []).append((seq, line))

            for chapter, items in groups.items():
                items.sort()
                for (prev_seq, _), (next_seq, next_line) in pairwise(items):
                    if next_seq - prev_seq <= 1:
                        continue
                    prefix = f"{chapter}-" if chapter != "0" else ""
                    issues.append(
                        Issue(
                            rule=self.id,
                            line=next_line,
                            column=1,
                            message=(
                                f"{kind} {prefix}{prev_seq} 之后跳到 {prefix}{next_seq}，"
                                f"缺少 {prefix}{prev_seq + 1}"
                            ),
                        )
                    )
        return issues


class CaptionReferenceRule(Rule):
    """ST-003：正文引用了不存在的图/表。"""

    id = "ST-003"
    description = "引用了不存在的图表"
    fixable = False

    def check(self, text: str) -> list[Issue]:
        defined = {(kind, number) for kind, number, _ in _captions(text)}
        issues = []
        for index, line in enumerate(_masked_lines(text), start=1):
            if CAPTION_RE.match(line):
                continue
            for match in REFERENCE_RE.finditer(line):
                key = (match.group(1), _normalize(match.group(2)))
                if key in defined:
                    continue
                issues.append(
                    Issue(
                        rule=self.id,
                        line=index,
                        column=match.start() + 1,
                        message=f"正文引用了不存在的{match.group(1)} {match.group(2)}",
                    )
                )
        return issues


class AbstractRule(Rule):
    """ST-005：缺少摘要或关键词。"""

    id = "ST-005"
    description = "摘要/关键词缺失"
    fixable = False

    def check(self, text: str) -> list[Issue]:
        lines = _masked_lines(text)
        issues = []
        if not any(ABSTRACT_RE.match(line) for line in lines):
            issues.append(
                Issue(
                    rule=self.id,
                    line=1,
                    column=1,
                    message="未找到摘要（课程报告通常需要）",
                    severity="info",
                )
            )
        if not any(KEYWORD_RE.match(line) for line in lines):
            issues.append(
                Issue(
                    rule=self.id,
                    line=1,
                    column=1,
                    message="未找到关键词（课程报告通常需要）",
                    severity="info",
                )
            )
        return issues


RULES = [
    HeadingLevelRule(),
    CaptionNumberRule(),
    CaptionReferenceRule(),
    AbstractRule(),
]
