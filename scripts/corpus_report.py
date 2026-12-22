"""扫描语料目录，统计每条规则的问题数，输出 Markdown 基线报告。"""

import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path

from fidelitygate.engine import check_text


def main() -> int:
    parser = argparse.ArgumentParser(description="语料基线报告")
    parser.add_argument("corpus", nargs="?", default="examples/corpus/docs", help="语料目录")
    parser.add_argument("-o", "--out", default="examples/corpus/corpus-report.md", help="输出文件")
    args = parser.parse_args()

    root = Path(args.corpus)
    if not root.is_dir():
        print(f"目录不存在：{root}")
        return 2

    files = sorted(root.rglob("*.md"))
    if not files:
        print(f"{root} 下没有 .md 文件")
        return 1

    rows = []
    totals = Counter()
    per_rule_files = Counter()

    for path in files:
        text = path.read_text(encoding="utf-8")
        issues = check_text(text)
        counts = Counter(item.rule for item in issues)
        totals.update(counts)
        for rule in counts:
            per_rule_files[rule] += 1
        rows.append((path.relative_to(root), len(issues), counts))

    lines = [
        "# 语料基线报告",
        "",
        f"- 生成时间：{datetime.now():%Y-%m-%d %H:%M}",
        f"- 目录：`{root}`",
        f"- 文件数：{len(files)}",
        f"- 问题总数：{sum(totals.values())}",
        "",
        "## 逐文件",
        "",
        "| 文件 | 问题数 | 规则分布 |",
        "|---|---|---|",
    ]
    for rel, count, counts in rows:
        detail = "、".join(f"{rule}×{n}" for rule, n in sorted(counts.items())) or "—"
        lines.append(f"| {rel} | {count} | {detail} |")

    lines += ["", "## 按规则汇总", "", "| 规则 | 次数 | 涉及文件数 |", "|---|---|---|"]
    for rule, count in sorted(totals.items()):
        lines.append(f"| {rule} | {count} | {per_rule_files[rule]} |")
    lines.append("")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\n已写入：{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
