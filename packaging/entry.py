"""PyInstaller 入口：默认启动 GUI，`--selftest` 用于验证打包结果。"""

import subprocess
import sys
from pathlib import Path


def selftest() -> int:
    from fidelitygate.engine import check_text
    from fidelitygate.fix import apply_fixes
    from fidelitygate.pandoc import find_pandoc
    from fidelitygate.verify import verify_docx

    base = Path(sys.executable).parent
    lines = []

    sample = '# 标题\n\n使用Python,他说"你好"。\n'
    issues = check_text(sample)
    lines.append(f"check: {len(issues)} issues")

    fixed, changes = apply_fixes(sample)
    lines.append(f"fix: {len(changes)} changes")

    work = base / "selftest"
    work.mkdir(exist_ok=True)
    markdown = work / "demo.fixed.md"
    markdown.write_text(fixed, encoding="utf-8")

    pandoc = find_pandoc()
    lines.append(f"pandoc: {pandoc or 'NOT FOUND'}")

    if pandoc:
        template = Path(getattr(sys, "_MEIPASS", base)) / "templates" / "reference.docx"
        lines.append(f"template exists: {template.exists()}")
        docx = work / "demo.fixed.docx"
        command = [pandoc, str(markdown), "--reference-doc", str(template), "--toc", "-o", str(docx)]
        try:
            subprocess.run(command, check=True, capture_output=True)
            remaining = verify_docx(docx)
            lines.append(f"preview: OK ({docx.stat().st_size} bytes)")
            lines.append(f"verify: {len(remaining)} issues")
            for item in remaining:
                lines.append(f"  {item.rule} {item.message}")
        except subprocess.CalledProcessError as error:
            detail = error.stderr.decode("utf-8", "replace")[:300]
            lines.append(f"preview: FAIL {detail}")

    (base / "selftest.log").write_text("\n".join(lines), encoding="utf-8")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())

    from fidelitygate.gui import main

    main()
