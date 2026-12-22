"""把保真 Findings 压缩成少量根因动作（repair plan）。

MVP 的最小化规则：同一来源、同一属性、同一期望值的多个段落问题合并为一个动作；
每个 Finding 只归因到一个来源，因此动作集合互不重叠。后续可在这个接口上扩展
“动作覆盖多个 Finding”的集合覆盖优化，而不改变输出结构。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

from .verify import Expectation, collect_fidelity_findings


@dataclass
class RepairAction:
    id: str
    layer: str
    target: str
    prop: str
    expected: str
    theme_attr: str | None
    fixes: int
    rules: list[str] = field(default_factory=list)
    action: str = ""


def build_repair_plan(path: Path, expect: Expectation | None = None) -> dict:
    expect = expect or Expectation()
    findings = collect_fidelity_findings(path, expect)
    buckets: dict[tuple, dict] = {}
    for finding in findings:
        if finding.rule == "CV-005":
            layer = "conversion"
            target = finding.action_target or "pandoc"
        elif finding.rule == "CV-006":
            layer = "output"
            target = finding.action_target or (
                "run" if finding.source_kind == "run" else finding.source_style
            )
        else:
            layer = "reference_template"
            target = finding.action_target or finding.source_style
        key = (
            layer,
            target,
            finding.prop,
            finding.expected,
            finding.theme_attr,
            finding.source_kind,
        )
        bucket = buckets.get(key)
        if bucket is None:
            bucket = {
                "layer": layer,
                "target": target,
                "prop": finding.prop,
                "expected": finding.expected,
                "theme_attr": finding.theme_attr,
                "fixes": 0,
                "rules": set(),
                "action": finding.action,
            }
            buckets[key] = bucket
        bucket["fixes"] += finding.count
        bucket["rules"].add(finding.rule)

    actions: list[RepairAction] = []
    for bucket in sorted(buckets.values(), key=lambda item: (-item["fixes"], item["target"])):
        actions.append(
            RepairAction(
                id=f"A{len(actions) + 1}",
                layer=bucket["layer"],
                target=bucket["target"],
                prop=bucket["prop"],
                expected=bucket["expected"],
                theme_attr=bucket["theme_attr"],
                fixes=bucket["fixes"],
                rules=sorted(bucket["rules"]),
                action=bucket["action"],
            )
        )

    return {
        "source": str(path),
        "expected": asdict(expect),
        "total_paragraph_issues": sum(item.count for item in findings),
        "root_causes": len(actions),
        "actions": [asdict(item) for item in actions],
        "note": (
            "MVP：按根因来源合并；每个 Finding 只归因到一个来源，动作互不重叠。"
            "跨动作覆盖优化（集合覆盖）留作后续。"
        ),
    }
