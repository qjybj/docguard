from __future__ import annotations

import argparse
import json
import subprocess
import sys
import unicodedata
from pathlib import Path

from . import __version__
from .engine import check_text
from .fix import apply_fixes, write_changes_json, write_diff_html
from .pandoc import find_pandoc
from .verify import verify_docx


def _display_width(text: str) -> int:
    """终端显示宽度：中日韩全角字符占两列。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _pad(text: str, width: int) -> str:
    """按显示宽度右侧补空格，让中文列也能对齐。"""
    return text + " " * max(0, width - _display_width(text))


def _print_issues(issues, path: Path) -> None:
    if not issues:
        print(f"{path}: 没有发现问题")
        return

    rows = [(f"{item.line}:{item.column}", item.rule, item.message) for item in issues]
    header_cells = ("行:列", "规则", "描述")
    width = [
        max(_display_width(row[index]) for row in [header_cells, *rows])
        for index in range(3)
    ]

    print(f"{path}: {len(issues)} 个问题\n")
    header = "  ".join(_pad(cell, w) for cell, w in zip(header_cells, width))
    print(header)
    print("-" * _display_width(header))
    for row in rows:
        print("  ".join(_pad(cell, w) for cell, w in zip(row, width)))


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

    fix = subparsers.add_parser("fix", help="自动修复 Markdown（仅 L1 安全项）")
    fix.add_argument("path", help="待修复的 .md 文件")
    fix.add_argument("-o", "--out", default="out", help="输出目录（默认 out/）")
    fix.add_argument("--preview", action="store_true", help="同时生成 fixed.docx 预览")
    fix.add_argument("--reference", help="reference.docx 模板路径")
    fix.add_argument("--toc", action="store_true", help="生成 Word 时插入目录")
    fix.add_argument("--apply", action="store_true", help="覆盖原文件（先备份 .bak）")

    subparsers.add_parser("gui", help="启动图形界面")

    args = parser.parse_args(argv)

    if args.command == "gui":
        from .gui import main as gui_main

        gui_main()
        return 0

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

    if args.command == "fix":
        path = Path(args.path)
        if not path.is_file():
            print(f"文件不存在：{path}", file=sys.stderr)
            return 2
        text = path.read_text(encoding="utf-8")
        fixed, changes = apply_fixes(text)
        if not changes:
            print(f"{path}: 没有可自动修复的问题")
            return 0

        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = path.stem
        fixed_path = out_dir / f"{stem}.fixed.md"
        changes_path = out_dir / f"{stem}.changes.json"
        diff_path = out_dir / f"{stem}.diff.html"

        fixed_path.write_text(fixed, encoding="utf-8")
        write_changes_json(changes_path, path, changes)
        write_diff_html(diff_path, text, fixed, path.name, fixed_path.name)

        for item in changes:
            print(f"{item.line:>4}:{item.column:<3} {item.rule}  {item.before!r} -> {item.after!r}")
        print(f"\n共修复 {len(changes)} 处")
        print(f"  修复后：{fixed_path}")
        print(f"  变更记录：{changes_path}")
        print(f"  对比报告：{diff_path}")

        if args.preview:
            pandoc = find_pandoc()
            if pandoc is None:
                print("找不到 pandoc：请设置 PANDOC 环境变量或安装到默认路径", file=sys.stderr)
                return 2
            docx_path = out_dir / f"{stem}.fixed.docx"
            cmd = [pandoc, str(fixed_path), "-o", str(docx_path)]
            if args.reference:
                cmd += ["--reference-doc", args.reference]
            if args.toc:
                cmd.append("--toc")
            subprocess.run(cmd, check=True)
            print(f"  Word 预览：{docx_path}")

        if args.apply:
            backup = path.with_name(path.name + ".bak")
            backup.write_text(text, encoding="utf-8")
            path.write_text(fixed, encoding="utf-8")
            print(f"  已覆盖原文件（备份：{backup.name}）")

        return 0

    return 0
