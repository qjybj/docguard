"""Day 3：端到端跑通 convert -> verify，产出 0 问题的 docx。

流程：
1. 基于 pandoc 默认 reference.docx 定制模板（宋体 12、黑体 16、1.5 倍行距）
2. pandoc 转换，带 --toc
3. fidelitygate verify 校验，期望 0 问题
"""

import os
import subprocess
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from fidelitygate.verify import verify_docx

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "spike" / "out"
PANDOC = os.environ.get("PANDOC", r"D:\tools\pandoc\pandoc-3.13\pandoc.exe")


def hard_set(style, name: str, size: float) -> None:
    style.font.name = name
    style.font.size = Pt(size)
    rfonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), name)
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        key = qn(f"w:{attr}")
        if key in rfonts.attrib:
            del rfonts.attrib[key]


def ensure_reference() -> Path:
    path = OUT / "reference.docx"
    if not path.exists():
        OUT.mkdir(parents=True, exist_ok=True)
        data = subprocess.run(
            [PANDOC, "--print-default-data-file", "reference.docx"], capture_output=True, check=True
        ).stdout
        path.write_bytes(data)
    return path


def build_good_reference() -> Path:
    document = Document(str(ensure_reference()))
    hard_set(document.styles["Normal"], "宋体", 12)
    document.styles["Normal"].paragraph_format.line_spacing = 1.5
    hard_set(document.styles["Heading 1"], "黑体", 16)
    path = OUT / "reference_good.docx"
    document.save(str(path))
    return path


def main() -> int:
    reference = build_good_reference()
    target = OUT / "demo_good.docx"
    subprocess.run(
        [
            PANDOC,
            str(ROOT / "examples" / "demo.md"),
            "--reference-doc",
            str(reference),
            "--toc",
            "-o",
            str(target),
        ],
        check=True,
    )
    print(f"已生成：{target}")

    issues = verify_docx(target)
    if issues:
        for item in issues:
            print(f"  {item.rule}  {item.message}")
        print(f"FAIL：{len(issues)} 个问题")
        return 1
    print("PASS：verify 未发现问题")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
