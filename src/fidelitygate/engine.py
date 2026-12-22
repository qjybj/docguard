from __future__ import annotations

from .model import Edit, Issue
from .rules.structure import RULES as STRUCTURE_RULES
from .rules.zh import RULES as ZH_RULES

RULES = ZH_RULES + STRUCTURE_RULES


def check_text(text: str, rules: list | None = None) -> list[Issue]:
    """对文本跑全部规则，按位置排序返回。"""
    rules = RULES if rules is None else rules
    issues: list[Issue] = []
    for rule in rules:
        issues.extend(rule.check(text))
    return sorted(issues, key=lambda item: (item.line, item.column, item.rule))


def collect_edits(text: str, rules: list | None = None) -> list[Edit]:
    rules = RULES if rules is None else rules
    edits: list[Edit] = []
    for rule in rules:
        edits.extend(rule.fix(text))

    seen = set()
    unique: list[Edit] = []
    for edit in sorted(edits, key=lambda e: (e.start, e.end, e.rule)):
        key = (edit.start, edit.end, edit.rule)
        if key in seen:
            continue
        seen.add(key)
        unique.append(edit)
    return unique


def fix_text(text: str, rules: list | None = None) -> str:
    """应用所有可自动修复的编辑，从后往前改，避免偏移错位。"""
    result = text
    for edit in reversed(collect_edits(text, rules)):
        result = result[: edit.start] + edit.replacement + result[edit.end :]
    return result
