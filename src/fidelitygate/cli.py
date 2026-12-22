from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__
from .engine import check_text
from .fix import apply_fixes, write_changes_json, write_diff_html
from .pandoc import find_pandoc
from .repair import build_repair_plan
from .template import template_check, template_fix
from .verify import Expectation, verify_docx


def _add_expectation_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--body-font", default="宋体", help="正文字体（默认 宋体）")
    parser.add_argument("--body-size", type=float, default=12.0, help="正文字号（默认 12pt）")
    parser.add_argument("--line-spacing", type=float, default=1.5, help="正文行距（默认 1.5）")
    parser.add_argument("--heading-font", default="黑体", help="一级标题字体（默认 黑体）")
    parser.add_argument("--heading-size", type=float, default=16.0, help="一级标题字号（默认 16pt）")
    parser.add_argument("--no-toc", action="store_true", help="不要求目录")


def _expectation(args) -> Expectation:
    return Expectation(
        body_font=args.body_font,
        body_size=args.body_size,
        line_spacing=args.line_spacing,
        heading1_font=args.heading_font,
        heading1_size=args.heading_size,
        require_toc=not args.no_toc,
    )


def _print_issues(issues, path: Path, explain: bool = False) -> None:
    if not issues:
        print(f"{path}: 没有发现问题")
        return
    print(f"{path}: {len(issues)} 个问题\n")
    for item in issues:
        print(f"{item.line:>4}:{item.column:<3} {item.rule}  {item.message}")
        if explain:
            if getattr(item, "cause", None):
                print(f"       cause: {item.cause}")
            if getattr(item, "evidence", None):
                print(f"       evidence: {item.evidence}")
            if getattr(item, "action", None):
                print(f"       action: {item.action}")


def _print_plan(plan: dict, path: Path) -> None:
    if not plan["actions"]:
        print(f"{path}: 没有需要归因的问题")
        return
    print(
        f"{path}: {plan['total_paragraph_issues']} 个段落问题 → "
        f"{plan['root_causes']} 个修复动作（总成本 {plan['total_cost']:g}，"
        f"评估 {plan['candidates_evaluated']} 个候选）\n"
    )
    for action in plan["actions"]:
        print(
            f"[{action['id']}] {action['layer']} / {action['target']} / {action['prop']}  "
            f"fixes={action['fixes']}  cost={action['cost']:g}  "
            f"rules={','.join(action['rules'])}"
        )
        print(f"    {action['action']}")
        print(f"    覆盖：{','.join(action['covered_findings'])}")
    print(f"\n{plan['note']}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="fidelitygate", description="FidelityGate：Markdown→DOCX 保真归因与最小修复")
    parser.add_argument("--version", action="version", version=f"fidelitygate {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="检查 Markdown 规范")
    check.add_argument("path", help="待检查的 .md 文件")
    check.add_argument("--json", action="store_true", help="输出 JSON")

    verify = subparsers.add_parser("verify", help="校验 docx 并输出根因")
    verify.add_argument("path", help="待校验的 .docx 文件")
    verify.add_argument("--json", action="store_true", help="输出 JSON")
    verify.add_argument("--explain", action="store_true", help="显示根因来源与建议动作")
    _add_expectation_args(verify)

    repair = subparsers.add_parser("repair-plan", help="把保真问题压缩成最小修复动作")
    repair.add_argument("path", help="待分析的 .docx 文件")
    repair.add_argument("--json", action="store_true", help="输出 JSON")
    _add_expectation_args(repair)

    template = subparsers.add_parser("template-check", help="检查 reference.docx 的转换契约风险")
    template.add_argument("path", help="参考模板 .docx 文件")
    template.add_argument("--json", action="store_true", help="输出 JSON")

    tfix = subparsers.add_parser("template-fix", help="加固 reference.docx（备份后重写模板）")
    tfix.add_argument("path", help="参考模板 .docx 文件")
    tfix.add_argument("-o", "--out", help="输出路径（默认 <name>.fixed.docx）")
    tfix.add_argument("--apply", action="store_true", help="覆盖原模板，先备份 .bak")
    _add_expectation_args(tfix)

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
        issues = verify_docx(path, _expectation(args))
        if args.json:
            print(json.dumps([item.__dict__ for item in issues], ensure_ascii=False, indent=2))
        else:
            _print_issues(issues, path, explain=args.explain)
        return 0 if not issues else 1

    if args.command == "repair-plan":
        path = Path(args.path)
        if not path.is_file():
            print(f"文件不存在：{path}", file=sys.stderr)
            return 2
        plan = build_repair_plan(path, _expectation(args))
        if args.json:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
        else:
            _print_plan(plan, path)
        return 0 if not plan["actions"] else 1

    if args.command == "template-check":
        path = Path(args.path)
        if not path.is_file():
            print(f"文件不存在：{path}", file=sys.stderr)
            return 2
        issues = template_check(path)
        if args.json:
            print(json.dumps([item.__dict__ for item in issues], ensure_ascii=False, indent=2))
        else:
            _print_issues(issues, path)
        return 0 if not issues else 1

    if args.command == "template-fix":
        path = Path(args.path)
        if not path.is_file():
            print(f"文件不存在：{path}", file=sys.stderr)
            return 2
        out = Path(args.out) if args.out else None
        changed, target = template_fix(path, _expectation(args), out=out, apply=args.apply)
        print(f"已检查/加固 {len(changed)} 个样式：{', '.join(changed) or '（无变化）'}")
        print(f"输出：{target}")
        return 0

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
