from __future__ import annotations

from typing import List, Optional

from .model import Edit, Issue
from .rules.zh import RULES


def check_text(text: str, rules: Optional[list] = None) -> List[Issue]:
    """对文本跑全部规则，按位置排序返回。"""
    rules = RULES if rules is None else rules
    issues: List[Issue] = []
    for rule in rules:
        issues.extend(rule.check(text))
    return sorted(issues, key=lambda item: (item.line, item.column, item.rule))


def collect_edits(text: str, rules: Optional[list] = None) -> List[Edit]:
    rules = RULES if rules is None else rules
    edits: List[Edit] = []
    for rule in rules:
        edits.extend(rule.fix(text))

    seen = set()
    unique: List[Edit] = []
    for edit in sorted(edits, key=lambda e: (e.start, e.end, e.rule)):
        key = (edit.start, edit.end, edit.rule)
        if key in seen:
            continue
        seen.add(key)
        unique.append(edit)
    return unique


def fix_text(text: str, rules: Optional[list] = None) -> str:
    """应用所有可自动修复的编辑，从后往前改，避免偏移错位。"""
    result = text
    for edit in reversed(collect_edits(text, rules)):
        result = result[: edit.start] + edit.replacement + result[edit.end :]
    return result
