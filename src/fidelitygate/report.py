"""把检查结果格式化成文本，CLI 与 GUI 共用。"""

from __future__ import annotations

from .model import Issue


def format_issues(issues: list[Issue]) -> str:
    if not issues:
        return "没有发现问题。"
    lines = [f"共 {len(issues)} 个问题", ""]
    for item in issues:
        lines.append(f"{item.line:>4}:{item.column:<3} {item.rule}  {item.message}")
    return "\n".join(lines)
