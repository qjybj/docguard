"""独立脚本：生成 style-fidelity 基准报告（等价于 fidelitygate style-benchmark）。

用法：
    python scripts/style_fidelity_benchmark.py [参数...]
    python scripts/style_fidelity_benchmark.py --update-baseline
    python scripts/style_fidelity_benchmark.py --check
"""

from __future__ import annotations

import sys

from fidelitygate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["style-benchmark", *sys.argv[1:]]))
