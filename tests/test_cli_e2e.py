import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 注意：参考文献条目用英文，避开 ZH-002 会把 ". " 改成 "。" 的已知误报
CLEAN = (
    "# 标题\n\n## 摘要\n\n摘要内容。\n\n关键词：测试\n\n"
    "## 正文\n\n正文内容。\n\n## 参考文献\n\n"
    "[1] Zhang San. A Title[J]. Journal, 2023.\n"
)


def run_cli(*args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "docguard", *args],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


class CheckEndToEndTest(unittest.TestCase):
    def _write(self, tmp, name, text):
        path = Path(tmp) / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_dirty_file_reports_table_and_exit_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._write(tmp, "示例.md", "# 标题\n正文使用Python开发。\n")
            result = run_cli("check", str(src))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("ZH-001", result.stdout)
        self.assertIn("中英文之间建议加空格", result.stdout)
        self.assertIn("行:列", result.stdout)  # 表头出现 = 表格输出

    def test_clean_file_exit_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._write(tmp, "干净.md", CLEAN)
            result = run_cli("check", str(src))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("没有发现问题", result.stdout)