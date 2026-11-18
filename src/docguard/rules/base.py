from __future__ import annotations

import re

from ..model import Edit, Issue


class Rule:
    """规则基类。check 只读，fix 返回编辑列表。"""

    id = ""
    description = ""
    fixable = False

    def check(self, text: str) -> list[Issue]:
        raise NotImplementedError

    def fix(self, text: str) -> list[Edit]:
        return []


def pos_to_line_col(text: str, pos: int) -> tuple:
    """把字符偏移转成 (行号, 列号)，均从 1 开始。"""
    line = text.count("\n", 0, pos) + 1
    last_newline = text.rfind("\n", 0, pos)
    column = pos - last_newline
    return line, column


def _blank(line: str) -> str:
    return "".join("\n" if ch == "\n" else " " for ch in line)


def mask_code(text: str) -> str:
    """把围栏代码块和行内代码替换成等长空格，保持行号不变。

    规则只应作用于 mask_code 之后的文本，避免误报代码里的内容。
    """
    out = []
    in_fence = False
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append(_blank(line))
            continue
        out.append(_blank(line) if in_fence else line)
    masked = "".join(out)
    masked = re.sub(r"https?://\S+", lambda m: " " * len(m.group(0)), masked)
    return re.sub(r"`[^`\n]*`", lambda m: " " * len(m.group(0)), masked)


def is_cjk(char: str) -> bool:
    return bool(char) and "\u4e00" <= char <= "\u9fff"
