"""基准结果的落盘、baseline 比较与可视化报告（HTML）。"""

from __future__ import annotations

import html
import json
from pathlib import Path

THRESHOLD_DEFAULTS = {
    "max_regressions": 0,
    "required_variants": ["default", "explicit-font"],
}


def load_baseline(path: Path) -> dict | None:
    if not path or not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def flatten_matrix(matrix: dict) -> dict[str, str]:
    """{variant: {probe: cell}} -> {"variant|probe": "pass/ fail/ na"}。"""
    return {
        f"{variant}|{probe}": cell.get("status", "fail")
        for variant, row in matrix.items()
        for probe, cell in row.items()
    }


def aggregate_rate(pandoc_versions: list[dict]) -> float:
    passed = 0
    evaluated = 0
    for item in pandoc_versions:
        summary = item.get("summary", {})
        passed += int(summary.get("pass", 0))
        evaluated += int(summary.get("pass", 0)) + int(summary.get("fail", 0))
    return round(passed / evaluated, 4) if evaluated else 0.0


def compare_with_baseline(
    result: dict, baseline: dict | None, thresholds_override: dict | None = None
) -> dict:
    thresholds = dict(THRESHOLD_DEFAULTS)
    if baseline:
        thresholds.update(baseline.get("thresholds", {}))
    if thresholds_override:
        thresholds.update(thresholds_override)

    comparison = {
        "status": "not_checked",
        "thresholds": thresholds,
        "versions_compared": [],
        "versions_missing": [],
        "regressions": [],
        "improvements": [],
        "changes": [],
        "threshold_breaches": [],
    }
    if baseline is None:
        comparison["status"] = "no_baseline"
        return comparison

    base_versions = baseline.get("pandoc_versions", {})
    for item in result.get("pandoc_versions", []):
        version = item["version"]
        recorded = base_versions.get(version)
        if not recorded:
            comparison["versions_missing"].append(version)
            continue
        comparison["versions_compared"].append(version)
        base_cells = recorded.get("cells", {})
        current_cells = flatten_matrix(item.get("matrix", {}))
        for key in sorted(set(base_cells) | set(current_cells)):
            base_status = base_cells.get(key, "n/a")
            current_status = current_cells.get(key, "n/a")
            if base_status == current_status:
                continue
            variant, _sep, probe = key.partition("|")
            entry = {
                "key": key,
                "variant": variant,
                "probe": probe,
                "baseline": base_status,
                "current": current_status,
            }
            if base_status == "pass" and current_status == "fail":
                comparison["regressions"].append(entry)
            elif base_status == "fail" and current_status == "pass":
                comparison["improvements"].append(entry)
            else:
                comparison["changes"].append(entry)

        for variant in thresholds.get("required_variants", []):
            failed = [
                probe
                for probe, cell in item.get("matrix", {}).get(variant, {}).items()
                if cell.get("status") != "pass"
            ]
            if failed:
                comparison["threshold_breaches"].append(
                    {
                        "version": version,
                        "type": "required_variant_failed",
                        "variant": variant,
                        "failed": failed,
                    }
                )
        minimum = thresholds.get("min_pass_rate")
        rate = item.get("summary", {}).get("pass_rate")
        if minimum is not None and rate is not None and rate < minimum:
            comparison["threshold_breaches"].append(
                {
                    "version": version,
                    "type": "min_pass_rate",
                    "expected": minimum,
                    "actual": rate,
                }
            )

    max_regressions = thresholds.get("max_regressions", 0)
    if comparison["threshold_breaches"] or len(comparison["regressions"]) > max_regressions:
        comparison["status"] = "regression"
    elif comparison["versions_compared"]:
        comparison["status"] = "ok"
    else:
        comparison["status"] = "new_version" if base_versions else "no_baseline"
    return comparison


def build_baseline(
    result: dict,
    existing: dict | None = None,
    min_pass_rate: float | None = None,
) -> dict:
    thresholds = dict(THRESHOLD_DEFAULTS)
    if existing:
        thresholds.update(existing.get("thresholds", {}))
    if min_pass_rate is not None:
        thresholds["min_pass_rate"] = min_pass_rate
    elif "min_pass_rate" not in thresholds:
        thresholds["min_pass_rate"] = aggregate_rate(result.get("pandoc_versions", []))

    baseline = {
        "schema": 1,
        "benchmark": "style-fidelity",
        "recorded_at": result.get("generated_at"),
        "recorded_with": result.get("environment", {}),
        "contract": result.get("contract", {}).get("probes", {}),
        "samples": {item["id"]: item["sha256"] for item in result.get("samples", [])},
        "thresholds": thresholds,
        "pandoc_versions": {},
    }
    if existing:
        baseline["pandoc_versions"].update(existing.get("pandoc_versions", {}))
    for item in result.get("pandoc_versions", []):
        baseline["pandoc_versions"][item["version"]] = {
            "reported_version": item.get("reported_version") or item["version"],
            "summary": item.get("summary", {}),
            "pass_rate": item.get("summary", {}).get("pass_rate", 0.0),
            "cells": flatten_matrix(item.get("matrix", {})),
        }
    return baseline


def write_baseline(path: Path, baseline: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(baseline, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


def write_reports(result: dict, out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "report.json"
    html_path = out_dir / "report.html"
    json_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    html_path.write_text(render_html(result), encoding="utf-8")
    return {"json": json_path, "html": html_path}


def _e(value) -> str:
    return html.escape(str(value))


def _cell_title(cell: dict) -> str:
    parts = [f"expected={cell.get('expected')}", f"actual={cell.get('actual')}"]
    if cell.get("source"):
        parts.append(f"source={cell.get('source')}")
    if cell.get("theme_attr"):
        parts.append(f"theme={cell.get('theme_attr')}")
    if cell.get("detail"):
        parts.append(str(cell.get("detail")))
    return " | ".join(parts)


def _markup_matrix(matrix: dict, probe_ids: list[str]) -> str:
    rows = []
    for variant, row in matrix.items():
        cells = []
        for probe in probe_ids:
            cell = row.get(probe, {"status": "n/a"})
            status = cell.get("status", "n/a")
            symbol = {"pass": "✓", "fail": "✗"}.get(status, "–")
            cells.append(
                f'<td class="{_e(status)}" title="{_e(_cell_title(cell))}">{symbol}</td>'
            )
        rows.append(f"<tr><th class='rowhead'>{_e(variant)}</th>{''.join(cells)}</tr>")
    head = "".join(f"<th>{_e(probe)}</th>" for probe in probe_ids)
    return (
        "<div class='scroll'><table class='matrix'>"
        f"<thead><tr><th>变体</th>{head}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def render_html(result: dict) -> str:
    probe_ids = [probe["id"] for probe in result.get("probes", [])]
    parts: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="zh-CN"><head><meta charset="utf-8">',
        "<title>FidelityGate · style-fidelity 基准</title>",
        "<style>",
        "body{font-family:'Segoe UI','Microsoft YaHei',sans-serif;margin:24px;color:#222}",
        "h1{font-size:22px}h2{font-size:17px;margin-top:28px}",
        "table{border-collapse:collapse;font-size:12px;margin:8px 0}",
        "th,td{border:1px solid #cfd4da;padding:3px 6px;text-align:center}",
        "th.rowhead{text-align:left;white-space:nowrap;background:#f5f7fa}",
        "td.pass{background:#e3f5e6}td.fail{background:#fde8e8}td.na{color:#999}",
        ".scroll{overflow-x:auto;max-width:100%}",
        ".meta{color:#555;font-size:13px;line-height:1.7}",
        "code{background:#f2f3f5;padding:1px 4px;border-radius:3px}",
        ".ok{color:#1a7f37}.bad{color:#b42318}",
        "</style></head><body>",
        "<h1>FidelityGate · style-fidelity 基准</h1>",
        "<p class='meta'>",
        f"生成时间：{_e(result.get('generated_at', ''))}<br>",
        (
            f"环境：{_e(result.get('environment', {}).get('python'))} / "
            f"{_e(result.get('environment', {}).get('platform'))} / "
            f"commit {_e(result.get('environment', {}).get('git_commit') or '未知')}<br>"
        ),
        f"契约来源：<code>{_e(result.get('contract', {}).get('source', ''))}</code>",
        "</p>",
    ]

    baseline = result.get("baseline")
    if baseline:
        parts.append(
            f"<p class='meta'>baseline 状态：<b>{_e(baseline.get('status'))}</b>"
            f"（比较版本：{_e(', '.join(baseline.get('versions_compared', [])) or '无')}；"
            f"回归：{len(baseline.get('regressions', []))}；"
            f"阈值越界：{len(baseline.get('threshold_breaches', []))}）</p>"
        )
    if result.get("notes"):
        parts.append(
            "<p class='meta'>备注：" + "；".join(_e(text) for text in result["notes"]) + "</p>"
        )

    for item in result.get("pandoc_versions", []):
        parts.append(f"<h2>pandoc {_e(item.get('version'))}</h2>")
        parts.append(
            f"<p class='meta'>实际版本 {_e(item.get('reported_version') or item.get('version'))} · "
            f"通过 {item.get('summary', {}).get('pass')} / "
            f"失败 {item.get('summary', {}).get('fail')} / "
            f"n/a {item.get('summary', {}).get('na')} · "
            f"通过率 {item.get('summary', {}).get('pass_rate')}</p>"
        )
        parts.append(_markup_matrix(item.get("matrix", {}), probe_ids))
        summary_rows = []
        for variant, summary in item.get("variant_summary", {}).items():
            match = summary.get("predictions_match")
            match_text = "—" if match is None else ("一致" if match else "不一致")
            summary_rows.append(
                "<tr>"
                f"<th class='rowhead'>{_e(variant)}</th>"
                f"<td>{summary.get('pass')}</td><td>{summary.get('fail')}</td>"
                f"<td>{summary.get('na')}</td><td>{summary.get('pass_rate')}</td>"
                f"<td>{_e(match_text)}</td></tr>"
            )
        parts.append(
            "<table><thead><tr><th>变体</th><th>pass</th><th>fail</th><th>n/a</th>"
            f"<th>通过率</th><th>预期失败</th></tr></thead><tbody>{''.join(summary_rows)}</tbody></table>"
        )

    oracle = result.get("oracle", {})
    parts.append("<h2>Word COM oracle（字体 / 字号）</h2>")
    parts.append(
        f"<p class='meta'>状态：<b>{_e(oracle.get('status'))}</b>"
        + (f"；{_e(oracle.get('reason'))}" if oracle.get("reason") else "")
        + "</p>"
    )
    if oracle.get("summary"):
        summary = oracle["summary"]
        parts.append(
            f"<p class='meta'>核对 {oracle.get('docs_checked')} 个 docx："
            f"匹配 {summary.get('matched')}，不一致 {summary.get('mismatches')}，"
            f"跳过 {summary.get('skipped')}</p>"
        )
    if oracle.get("mismatches"):
        parts.append(
            "<table><thead><tr><th>doc</th><th>style</th><th>属性</th>"
            "<th>FidelityGate</th><th>Word</th></tr></thead><tbody>"
            + "".join(
                "<tr>"
                f"<td>{_e(item.get('doc'))}</td><td>{_e(item.get('style'))}</td>"
                f"<td>{_e(item.get('prop'))}</td>"
                f"<td>{_e(item.get('fidelitygate'))}</td><td>{_e(item.get('word'))}</td>"
                "</tr>"
                for item in oracle["mismatches"]
            )
            + "</tbody></table>"
        )
    if oracle.get("boundaries"):
        parts.append(
            "<ul>" + "".join(f"<li>{_e(text)}</li>" for text in oracle["boundaries"]) + "</ul>"
        )

    parts.append("<h2>样例与变体</h2>")
    parts.append(
        "<table><thead><tr><th>样例</th><th>sha256</th></tr></thead><tbody>"
        + "".join(
            f"<tr><td>{_e(item['id'])}</td><td><code>{_e(item['sha256'][:16])}…</code></td></tr>"
            for item in result.get("samples", [])
        )
        + "</tbody></table>"
    )
    parts.append(
        "<table><thead><tr><th>变体</th><th>说明</th><th>预期失败探针</th></tr></thead><tbody>"
        + "".join(
            "<tr>"
            f"<th class='rowhead'>{_e(item['id'])}</th>"
            f"<td style='text-align:left'>{_e(item.get('description', ''))}</td>"
            f"<td style='text-align:left'>{_e(', '.join(item.get('expected_failures', [])) or '无')}</td>"
            "</tr>"
            for item in result.get("variants", [])
        )
        + "</tbody></table>"
    )

    if result.get("uncovered_dimensions"):
        parts.append("<h2>不覆盖的样式维度</h2><ul>")
        parts.extend(f"<li>{_e(line)}</li>" for line in result["uncovered_dimensions"])
        parts.append("</ul>")

    parts.append("</body></html>")
    return "\n".join(parts) + "\n"
