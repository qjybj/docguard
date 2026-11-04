"""L1 自动修复：应用规则产生的文本区间编辑，并生成变更记录与 diff。"""

from __future__ import annotations

import difflib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .engine import collect_edits
from .rules.base import pos_to_line_col


@dataclass
class Change:
    rule: str
    line: int
    column: int
    before: str
    after: str


def apply_fixes(text: str) -> tuple[str, list[Change]]:
    """返回 (修复后文本, 变更列表)。从后往前应用，避免偏移错位。"""
    edits = collect_edits(text)
    changes: list[Change] = []
    result = text

    for edit in reversed(edits):
        line, column = pos_to_line_col(text, edit.start)
        changes.append(
            Change(
                rule=edit.rule,
                line=line,
                column=column,
                before=text[edit.start : edit.end],
                after=edit.replacement,
            )
        )
        result = result[: edit.start] + edit.replacement + result[edit.end :]

    changes.reverse()
    return result, changes


def write_changes_json(path: Path, source: Path, changes: list[Change]) -> None:
    payload = {
        "source": str(source),
        "count": len(changes),
        "changes": [asdict(item) for item in changes],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_diff_html(
    path: Path, original: str, fixed: str, from_name: str = "原文件", to_name: str = "修复后"
) -> None:
    html = difflib.HtmlDiff(wrapcolumn=100).make_file(
        original.splitlines(),
        fixed.splitlines(),
        fromdesc=from_name,
        todesc=to_name,
        context=False,
    )
    path.write_text(html, encoding="utf-8")
