"""style-fidelity 基准：模板变体 × 样式探针 × pandoc 版本。

对外入口：
- ``run_benchmark(options)``：执行完整基准，返回结果并写出 report.json / report.html。
- ``build_variants(base, out_dir, only=...)``：生成 reference.docx 变体。
- ``measure_docx(path)`` / ``extract_contract(path)``：读取有效样式与契约。
"""

from .oracle import BOUNDARIES as ORACLE_BOUNDARIES
from .probes import (
    PROBE_IDS,
    PROBES,
    aggregate_cells,
    evaluate_measure,
    extract_contract,
    measure_docx,
    summarize_matrix,
)
from .report import compare_with_baseline, load_baseline
from .runner import (
    BENCHMARK_NAME,
    UNCOVERED_DIMENSIONS,
    BenchmarkError,
    BenchmarkOptions,
    check_status,
    discover_pandocs,
    find_repo_root,
    run_benchmark,
)
from .variants import VARIANTS, build_variants

__all__ = [
    "BENCHMARK_NAME",
    "ORACLE_BOUNDARIES",
    "PROBES",
    "PROBE_IDS",
    "UNCOVERED_DIMENSIONS",
    "VARIANTS",
    "BenchmarkError",
    "BenchmarkOptions",
    "aggregate_cells",
    "build_variants",
    "check_status",
    "compare_with_baseline",
    "discover_pandocs",
    "evaluate_measure",
    "extract_contract",
    "find_repo_root",
    "load_baseline",
    "measure_docx",
    "run_benchmark",
    "summarize_matrix",
]
