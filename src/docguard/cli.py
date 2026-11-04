from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .engine import check_text
from .verify import verify_docx


def _print_issues(issues, path: Path) -> None:
    if not issues:
        print(f"{path}: 没有发现问题")
        return
    print(f"{path}: {len(issues)} 个问题\n")
    for item in issues:
        print(f"{item.line:>4}:{item.column:<3} {item.rule}  {item.message}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="docguard", description="中文课程文档质量门禁")
    parser.add_argument("--version", action="version", version=f"docguard {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="检查 Markdown 规范")
    check.add_argument("path", help="待检查的 .md 文件")
    check.add_argument("--json", action="store_true", help="输出 JSON")

    verify = subparsers.add_parser("verify", help="校验 docx 是否符合模板")
    verify.add_argument("path", help="待校验的 .docx 文件")
    verify.add_argument("--json", action="store_true", help="输出 JSON")

    args = parser.parse_args(argv)

    if args.command == "check":
        path = Path(args.path)
        if not path.is_file():
            print(f"文件不存在：{path}", file=sys.stderr)
            return 2
        text = path.read_text(encoding="utf-8")
        issues = check_text(text)
        if args.json:
            print(json.dumps([item.__dict__ for item in issues], ensure_ascii=False, indent=2))
        else:
            _print_issues(issues, path)
        return 0 if not issues else 1

    if args.command == "verify":
        path = Path(args.path)
        if not path.is_file():
            print(f"文件不存在：{path}", file=sys.stderr)
            return 2
        issues = verify_docx(path)
        if args.json:
            print(json.dumps([item.__dict__ for item in issues], ensure_ascii=False, indent=2))
        else:
            _print_issues(issues, path)
        return 0 if not issues else 1

    return 0
