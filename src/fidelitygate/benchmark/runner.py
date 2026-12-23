"""style-fidelity 基准的编排：构建变体 → pandoc 转换 → 探针判定 → 矩阵 / baseline / 报告。"""

from __future__ import annotations

import hashlib
import platform
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .. import __version__
from ..pandoc import find_pandoc
from .oracle import BOUNDARIES as ORACLE_BOUNDARIES
from .oracle import run_word_oracle
from .probes import (
    PROBE_IDS,
    PROBES,
    aggregate_cells,
    evaluate_measure,
    extract_contract,
    measure_docx,
    summarize_matrix,
)
from .report import (
    build_baseline,
    compare_with_baseline,
    load_baseline,
    write_baseline,
    write_reports,
)
from .variants import build_variants

BENCHMARK_NAME = "style-fidelity"

UNCOVERED_DIMENSIONS = [
    "run 级直接格式与字符样式覆盖（verify 的 CV-006 覆盖，但本基准不测）。",
    "页眉、页脚、页码与分节设置。",
    "表格边框、填充、列宽与三线表样式。",
    "自动编号、字段、交叉引用与书签。",
    "图片、公式、文本框等非文本对象及其题注。",
    "渲染后的视觉结果（本基准只检查 docx 样式有效值，不渲染页面）。",
    "Word/WPS 与 LibreOffice 的渲染差异。",
]


class BenchmarkError(RuntimeError):
    """基准无法继续（缺少 pandoc、模板或样例）。"""


@dataclass
class BenchmarkOptions:
    root: Path | None = None
    out: Path | None = None
    baseline: Path | None = None
    update_baseline: bool = False
    check: bool = False
    oracle: str = "none"
    pandoc_specs: list[str] = field(default_factory=list)
    variants: list[str] | None = None
    samples: list[str] | None = None
    min_pass_rate: float | None = None


@dataclass(frozen=True)
class PandocBinary:
    version: str
    executable: str
    reported_version: str = ""


def find_repo_root(start: Path | None = None) -> Path:
    anchors = [Path(start).resolve()] if start else [Path.cwd().resolve()]
    anchors.append(Path(__file__).resolve())
    for anchor in anchors:
        for candidate in [anchor, *anchor.parents]:
            if (candidate / "templates" / "reference.docx").is_file() and (
                candidate / "benchmarks" / "style-fidelity" / "samples"
            ).is_dir():
                return candidate
    raise BenchmarkError(
        "找不到仓库根：需要 templates/reference.docx 与 benchmarks/style-fidelity/samples"
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def _git_commit(root: Path) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


def _pandoc_version(executable: str) -> str:
    try:
        proc = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    match = re.search(r"pandoc\s+(\S+)", proc.stdout or "")
    return match.group(1) if match else "unknown"


def discover_pandocs(specs: list[str]) -> list[PandocBinary]:
    """解析 --pandoc 覆盖项（VERSION=PATH 或 PATH）；未提供时使用 PATH/PANDOC 上的那一版。"""
    result: list[PandocBinary] = []
    seen: set[str] = set()
    if specs:
        for spec in specs:
            if "=" in spec:
                label, raw_path = spec.split("=", 1)
                label = label.strip() or None
                raw_path = raw_path.strip()
            else:
                label, raw_path = None, spec.strip()
            executable = Path(raw_path)
            if not executable.is_file():
                raise BenchmarkError(f"pandoc 不存在：{raw_path}")
            reported = _pandoc_version(str(executable))
            version = label or reported
            key = str(executable.resolve())
            if key in seen:
                continue
            seen.add(key)
            result.append(PandocBinary(version=version, executable=str(executable), reported_version=reported))
        return result

    executable = find_pandoc()
    if executable is None:
        raise BenchmarkError(
            "找不到 pandoc：请设置 PANDOC 环境变量、安装到 PATH，或用 --pandoc VERSION=PATH 指定"
        )
    reported = _pandoc_version(executable)
    return [PandocBinary(version=reported, executable=executable, reported_version=reported)]


def _convert(executable: str, sample: Path, reference: Path, dest: Path) -> str | None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    command = [
        executable,
        str(sample),
        "-o",
        str(dest),
        "--reference-doc",
        str(reference),
        "--toc",
    ]
    try:
        proc = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    if proc.returncode != 0:
        return (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()[:500]
    return None


def _fail_cells(contract: dict, detail: str) -> dict:
    return {
        probe_id: {"status": "fail", "expected": contract.get(probe_id), "actual": None, "detail": detail}
        for probe_id in PROBE_IDS
    }


def _overall_summary(matrices: dict[str, dict]) -> dict:
    summary = {"pass": 0, "fail": 0, "na": 0, "cells": 0, "pass_rate": 0.0}
    for matrix in matrices.values():
        item = summarize_matrix(matrix)
        summary["pass"] += item["pass"]
        summary["fail"] += item["fail"]
        summary["na"] += item["na"]
    summary["cells"] = summary["pass"] + summary["fail"]
    summary["pass_rate"] = (
        round(summary["pass"] / summary["cells"], 4) if summary["cells"] else 0.0
    )
    return summary


def run_benchmark(options: BenchmarkOptions) -> dict:
    """执行完整基准并写出 report.json / report.html（可选更新 baseline）。"""
    root = options.root.resolve() if options.root else find_repo_root()
    base_template = root / "templates" / "reference.docx"
    if not base_template.is_file():
        raise BenchmarkError(f"找不到基准模板：{base_template}")
    out_dir = (options.out or root / "out" / "style-fidelity").resolve()
    samples_dir = root / "benchmarks" / "style-fidelity" / "samples"
    sample_files = sorted(samples_dir.glob("*.md"))
    if options.samples:
        wanted = set(options.samples)
        sample_files = [path for path in sample_files if path.stem in wanted]
    if not sample_files:
        raise BenchmarkError(f"没有可用的 Markdown 样例：{samples_dir}")

    contract = extract_contract(base_template)
    variant_files = build_variants(base_template, out_dir, only=options.variants)
    if not variant_files:
        raise BenchmarkError("没有构建出任何模板变体，请检查 --variants")

    pandocs = discover_pandocs(options.pandoc_specs)
    variant_by_id = {item.spec.id: item for item in variant_files}
    notes: list[str] = []
    if len(pandocs) < 2:
        notes.append(
            "只检测到 1 个 pandoc 版本；需要版本对比时用 --pandoc VERSION=PATH 追加第二版（可重复）"
        )

    result: dict = {
        "schema": 1,
        "benchmark": BENCHMARK_NAME,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "environment": {
            "fidelitygate": __version__,
            "python": platform.python_version(),
            "platform": platform.platform(),
            "git_commit": _git_commit(root),
        },
        "contract": {"source": _rel(base_template, root), "probes": contract},
        "probes": [
            {
                "id": probe.id,
                "style": probe.style,
                "prop": probe.prop,
                "script": probe.script,
                "expected": contract.get(probe.id),
            }
            for probe in PROBES
        ],
        "samples": [
            {"id": path.stem, "path": _rel(path, root), "sha256": _sha256(path)}
            for path in sample_files
        ],
        "variants": [
            {
                "id": item.spec.id,
                "title": item.spec.title,
                "description": item.spec.description,
                "expected_failures": list(item.spec.expected_failures),
                "reference": _rel(item.path, root),
                "sha256": _sha256(item.path),
            }
            for item in variant_files
        ],
        "pandoc_versions": [],
        "notes": notes,
        "uncovered_dimensions": UNCOVERED_DIMENSIONS,
        "oracle": {"status": "not_run", "boundaries": ORACLE_BOUNDARIES},
        "baseline": {"status": "not_checked"},
    }

    oracle_docs: dict[str, Path] = {}
    oracle_measurements: dict[str, dict] = {}

    for pandoc in pandocs:
        matrix_by_variant: dict[str, dict] = {}
        runs: list[dict] = []
        for item in variant_files:
            per_sample: list[dict] = []
            for sample_path in sample_files:
                dest = (
                    out_dir
                    / "conversions"
                    / pandoc.version
                    / item.spec.id
                    / f"{sample_path.stem}.docx"
                )
                error = _convert(pandoc.executable, sample_path, item.path, dest)
                record: dict = {
                    "sample": sample_path.stem,
                    "docx": _rel(dest, root),
                    "error": error,
                }
                if error:
                    cells = _fail_cells(contract, f"pandoc failed: {error}")
                else:
                    measure = measure_docx(dest)
                    cells = evaluate_measure(measure, contract)
                    record["paragraph_styles"] = measure["paragraph_styles"]
                    doc_id = f"{pandoc.version}/{item.spec.id}/{sample_path.stem}"
                    oracle_docs[doc_id] = dest
                    oracle_measurements[doc_id] = measure
                record["cells"] = cells
                per_sample.append(cells)
                runs.append(record)
            matrix_by_variant[item.spec.id] = aggregate_cells(per_sample)

        variant_summary: dict[str, dict] = {}
        for variant_id, matrix in matrix_by_variant.items():
            summary = summarize_matrix(matrix)
            expected = sorted(variant_by_id[variant_id].spec.expected_failures)
            observed = sorted(probe for probe, cell in matrix.items() if cell.get("status") == "fail")
            summary["expected_failures"] = expected
            summary["observed_failures"] = observed
            summary["predictions_match"] = expected == observed
            variant_summary[variant_id] = summary

        result["pandoc_versions"].append(
            {
                "version": pandoc.version,
                "reported_version": pandoc.reported_version,
                "executable": pandoc.executable,
                "runs": runs,
                "matrix": matrix_by_variant,
                "variant_summary": variant_summary,
                "summary": _overall_summary(matrix_by_variant),
            }
        )

    if options.oracle == "com":
        result["oracle"] = run_word_oracle(oracle_docs, oracle_measurements)
    else:
        result["oracle"] = {
            "status": "not_run",
            "provider": "word-com",
            "reason": "未启用 --oracle com",
            "boundaries": ORACLE_BOUNDARIES,
        }

    baseline_path = options.baseline or root / "benchmarks" / "style-fidelity" / "baseline.json"
    existing = load_baseline(baseline_path)
    result["baseline"] = compare_with_baseline(
        result,
        existing,
        {"min_pass_rate": options.min_pass_rate} if options.min_pass_rate is not None else None,
    )
    result["baseline"]["baseline_path"] = str(baseline_path)
    if options.update_baseline:
        baseline = build_baseline(result, existing, options.min_pass_rate)
        write_baseline(baseline_path, baseline)
        result["baseline"] = compare_with_baseline(result, baseline)
        result["baseline"]["updated"] = True
        result["baseline"]["baseline_path"] = str(baseline_path)

    paths = write_reports(result, out_dir)
    result["report_paths"] = {key: str(value) for key, value in paths.items()}
    return result


def check_status(result: dict) -> int:
    """计算 --check 的退出码：有回归/阈值越界为 1，没有 baseline 可比为 2。"""
    status = result.get("baseline", {}).get("status")
    if status == "regression":
        return 1
    if status == "no_baseline":
        return 2
    return 0
