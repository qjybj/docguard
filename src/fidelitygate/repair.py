"""把保真 Findings 压缩成最小修复动作集（repair plan）。

v2 分三步：

1. 把 `verify` 产出的 Findings 归并成**根因组**（同规则、同来源、同实际值，与 0.5.0 一致）；
2. 为每组生成候选动作 —— 同一个问题可能被四个层分别修好：
   `reference_template`（改参考模板样式/主题）、`conversion`（改转换参数）、
   `source`（改源 Markdown）、`output`（成品兜底后处理）；
3. 用**确定性贪心集合覆盖**在“覆盖全部 Finding”的约束下选总成本最低的动作集合，
   并记录每个动作到底覆盖了哪些 Finding。

成本模型（数值越小越优先）：

| 动作层 | 基础成本 | 说明 |
| --- | --- | --- |
| `conversion` | 1 | 改一次转换参数（如 `--toc`），一次到位 |
| `reference_template` | 1 | 改参考模板的一个样式字段，一次到位 |
| `source` | 2 + 每处 1 | 改源 Markdown，需要逐块处理 |
| `output` | 4 + 每处 1 | 成品兜底后处理，风险最高 |

主题动作（`theme:<attr>`）额外 +2：改主题会影响整篇文档，必须比逐个样式修改
覆盖更多问题才值得。选贪心而非 ILP 的原因：Finding 数量通常在几十以内、动作数
更少，贪心已能把动作数压到接近最优，且实现可读、输出可复现（无第三方求解器依赖）。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

from .verify import Expectation, FidelityFinding, collect_fidelity_findings

# 各动作层的基础成本；越小越优先
LAYER_BASE_COST = {
    "reference_template": 1.0,
    "conversion": 1.0,
    "source": 2.0,
    "output": 4.0,
}

# 需要逐处修改的层，按“每覆盖一个问题段落”追加成本
PER_OCCURRENCE_COST = {
    "source": 1.0,
    "output": 1.0,
}

# 主题属性影响整篇文档，单独加风险成本
THEME_RISK_COST = 2.0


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
    cost: float = 0.0
    covered_findings: list[str] = field(default_factory=list)


@dataclass
class _Candidate:
    """一个候选动作：某层上的一个具体修改，以及它能覆盖的 Finding。"""

    layer: str
    target: str
    prop: str
    expected: str
    theme_attr: str | None
    action: str
    findings: list[str] = field(default_factory=list)
    rules: set[str] = field(default_factory=set)


def _prop_name(prop: str) -> str:
    return {"font": "字体", "font_size": "字号", "line_spacing": "行距"}.get(prop, "该属性")


def _finding_key(finding: FidelityFinding) -> tuple:
    """根因组的分组键：只按“哪一层改哪个目标的哪个属性”合并。

    0.5.0 还把 theme_attr 与 source_kind 放进键里，导致同一目标上“主题残留”和
    “显式错值”被拆成两个动作；v2 把它们合并成一个动作，这正是“一个动作覆盖多个
    根因组”的来源。
    """
    layer, target = _primary_target(finding)
    return (layer, target, finding.prop, finding.expected)


def _primary_target(finding: FidelityFinding) -> tuple[str, str]:
    """主候选动作所在层与目标（与 0.5.0 的归层规则保持一致）。"""
    if finding.rule == "CV-005":
        return "conversion", finding.action_target or "pandoc"
    if finding.rule == "CV-006":
        target = finding.action_target or (
            "run" if finding.source_kind == "run" else finding.source_style
        )
        return "output", target
    return "reference_template", finding.action_target or finding.source_style


def _candidates_for(finding: FidelityFinding) -> list[_Candidate]:
    """一个根因组可选的候选动作；覆盖范围由调用方按组员回填。"""
    layer, target = _primary_target(finding)
    primary = _Candidate(
        layer=layer,
        target=target,
        prop=finding.prop,
        expected=finding.expected,
        theme_attr=finding.theme_attr,
        action=finding.action,
    )
    candidates = [primary]
    if finding.rule == "CV-005":
        return candidates

    kind = _prop_name(finding.prop)
    if finding.rule != "CV-006":
        candidates.append(
            _Candidate(
                layer="source",
                target="markdown",
                prop=finding.prop,
                expected=finding.expected,
                theme_attr=finding.theme_attr,
                action=f"在源 Markdown 中为这类块显式指定{kind} {finding.expected}",
            )
        )
        candidates.append(
            _Candidate(
                layer="output",
                target="docx_post",
                prop=finding.prop,
                expected=finding.expected,
                theme_attr=finding.theme_attr,
                action=f"生成后统一修正 docx 中该{kind}（→ {finding.expected}）",
            )
        )
    return candidates


def _action_cost(
    candidate: _Candidate, covered: list[str], findings: dict[str, FidelityFinding]
) -> float:
    cost = LAYER_BASE_COST.get(candidate.layer, 4.0)
    cost += PER_OCCURRENCE_COST.get(candidate.layer, 0.0) * sum(
        findings[fid].count for fid in covered
    )
    if candidate.target.startswith("theme:"):
        cost += THEME_RISK_COST
    return round(cost, 2)


def _select_actions(
    candidates: list[_Candidate], findings: dict[str, FidelityFinding]
) -> list[tuple[_Candidate, list[str], float]]:
    """确定性贪心集合覆盖。

    每轮选“单位成本新覆盖 Finding 最多”的候选；平手时优先覆盖更多 Finding，
    再按成本、候选出现顺序兜底，保证同样输入永远得到同样计划。
    """
    remaining = set(findings)
    pool = list(candidates)
    chosen: list[tuple[_Candidate, list[str], float]] = []
    while remaining:
        best_key: tuple | None = None
        best: tuple[_Candidate, list[str], float] | None = None
        for index, candidate in enumerate(pool):
            fresh = [fid for fid in candidate.findings if fid in remaining]
            if not fresh:
                continue
            cost = _action_cost(candidate, fresh, findings)
            key = (cost / len(fresh), -len(fresh), cost, index)
            if best_key is None or key < best_key:
                best_key = key
                best = (candidate, fresh, cost)
        if best is None:
            break
        candidate, fresh, cost = best
        chosen.append((candidate, fresh, cost))
        remaining.difference_update(fresh)
    return chosen


def _fid_index(fid: str) -> int:
    return int(fid[1:])


def build_repair_plan(path: Path, expect: Expectation | None = None) -> dict:
    expect = expect or Expectation()
    raw_findings = collect_fidelity_findings(path, expect)

    findings: dict[str, FidelityFinding] = {}
    ids: list[str] = []
    for index, finding in enumerate(raw_findings, start=1):
        fid = f"F{index}"
        findings[fid] = finding
        ids.append(fid)

    # 1) 根因组：同层、同目标、同属性、同期望值合并
    group_members: dict[tuple, list[str]] = {}
    for fid in ids:
        group_members.setdefault(_finding_key(findings[fid]), []).append(fid)

    # 2) 候选动作：每组的主动作 + 主题/源文档/成品兜底动作
    candidates: list[_Candidate] = []
    seen: dict[tuple, _Candidate] = {}

    def add(candidate: _Candidate) -> None:
        identity = (candidate.layer, candidate.target, candidate.prop, candidate.expected)
        existing = seen.get(identity)
        if existing is None:
            seen[identity] = candidate
            candidates.append(candidate)
            return
        existing.findings = sorted(
            set(existing.findings) | set(candidate.findings), key=_fid_index
        )
        existing.rules |= candidate.rules

    for members in group_members.values():
        first = findings[members[0]]
        group_candidates = _candidates_for(first)
        # 主题动作要按“同一主题属性 + 同属性 + 同期望值”跨根因组合并
        if first.theme_attr:
            group_candidates.append(
                _Candidate(
                    layer="reference_template",
                    target=f"theme:{first.theme_attr}",
                    prop=first.prop,
                    expected=first.expected,
                    theme_attr=first.theme_attr,
                    action=(
                        f"修改参考模板主题属性 {first.theme_attr}：把"
                        f"{_prop_name(first.prop)}物化为 {first.expected}"
                        "（影响整篇文档，需先确认其他样式）"
                    ),
                )
            )
        for candidate in group_candidates:
            candidate.findings = list(members)
            candidate.rules = {findings[fid].rule for fid in members}
            add(candidate)

    # 3) 确定性贪心集合覆盖
    chosen = _select_actions(candidates, findings)

    actions: list[RepairAction] = []
    for candidate, covered, cost in chosen:
        actions.append(
            RepairAction(
                id="",
                layer=candidate.layer,
                target=candidate.target,
                prop=candidate.prop,
                expected=candidate.expected,
                theme_attr=candidate.theme_attr,
                fixes=sum(findings[fid].count for fid in covered),
                rules=sorted(candidate.rules),
                action=candidate.action,
                cost=cost,
                covered_findings=sorted(covered, key=_fid_index),
            )
        )
    actions.sort(key=lambda item: (-item.fixes, item.layer, item.target, item.prop))
    for index, action in enumerate(actions, start=1):
        action.id = f"A{index}"

    covered_ids = sorted(
        {fid for action in actions for fid in action.covered_findings}, key=_fid_index
    )
    uncovered = [fid for fid in ids if fid not in set(covered_ids)]

    return {
        "source": str(path),
        "expected": asdict(expect),
        "total_paragraph_issues": sum(item.count for item in raw_findings),
        "root_causes": len(actions),
        "actions": [asdict(item) for item in actions],
        "covered_findings": covered_ids,
        "uncovered_findings": uncovered,
        "total_cost": round(sum(item.cost for item in actions), 2),
        "candidates_evaluated": len(candidates),
        "cost_model": {
            "layer_base": LAYER_BASE_COST,
            "per_occurrence": PER_OCCURRENCE_COST,
            "theme_risk": THEME_RISK_COST,
            "note": "成本越小越优先；贪心按 成本/新覆盖 Finding 数 选，平手时优先覆盖更多 Finding。",
        },
        "findings": [
            {
                "id": fid,
                "rule": findings[fid].rule,
                "prop": findings[fid].prop,
                "expected": findings[fid].expected,
                "actual": findings[fid].actual,
                "style": findings[fid].style,
                "source_style": findings[fid].source_style,
                "source_kind": findings[fid].source_kind,
                "theme_attr": findings[fid].theme_attr,
                "count": findings[fid].count,
                "message": findings[fid].message,
            }
            for fid in ids
        ],
        "note": (
            "v2：候选动作覆盖 reference_template / conversion / source / output 四层，"
            "用确定性贪心集合覆盖选最小成本动作集；每个 Finding 至少被覆盖一次，"
            "但计划不会自动应用，应用入口仍是显式的 template-fix。"
        ),
    }
