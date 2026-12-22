"""定位 pandoc：环境变量 → 默认路径 → PATH。"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

DEFAULT_PANDOC = r"D:\tools\pandoc\pandoc-3.13\pandoc.exe"


def find_pandoc() -> str | None:
    candidates = (os.environ.get("PANDOC"), DEFAULT_PANDOC, shutil.which("pandoc"))
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    return None
