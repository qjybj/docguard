from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Issue:
    """一条检查结果。行号、列号均从 1 开始。"""

    rule: str
    line: int
    column: int
    message: str
    severity: str = "warning"  # error / warning / info
    fixable: bool = False
    suggestion: str | None = None
    cause: str | None = None
    evidence: str | None = None
    action: str | None = None


@dataclass
class Edit:
    """一处文本替换。start/end 是原始文本的字符偏移，左闭右开。"""

    start: int
    end: int
    replacement: str
    rule: str
