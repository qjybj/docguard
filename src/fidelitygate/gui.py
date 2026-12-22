"""FidelityGate 简易桌面界面（Tkinter）。

只是一个薄壳：选文件、点按钮、显示结果。所有逻辑仍由 engine / fix / verify 提供。
"""

from __future__ import annotations

import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from . import __version__
from .engine import check_text
from .fix import apply_fixes, write_changes_json, write_diff_html
from .pandoc import find_pandoc
from .report import format_issues
from .verify import verify_docx

FROZEN = getattr(sys, "frozen", False)
if FROZEN:
    # onefile 运行时资源在临时目录，输出必须放在 exe 旁边
    APP_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    WORK_DIR = Path(sys.executable).parent
else:
    APP_ROOT = Path(__file__).resolve().parents[2]
    WORK_DIR = APP_ROOT

TEMPLATE = APP_ROOT / "templates" / "reference.docx"


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(f"FidelityGate {__version__}")
        root.geometry("920x620")
        root.minsize(720, 480)

        self.path = tk.StringVar()
        self.out_dir = tk.StringVar(value=str(WORK_DIR / "out"))
        self.preview = tk.BooleanVar(value=True)
        self.toc = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="选择一个 Markdown 或 Word 文件")

        self._build()

    def _build(self) -> None:
        style = ttk.Style()
        style.configure("TButton", padding=6)

        main = ttk.Frame(self.root, padding=12)
        main.pack(fill="both", expand=True)

        file_row = ttk.Frame(main)
        file_row.pack(fill="x")
        ttk.Label(file_row, text="文件").pack(side="left")
        ttk.Entry(file_row, textvariable=self.path).pack(
            side="left", fill="x", expand=True, padx=6
        )
        ttk.Button(file_row, text="选择…", command=self.choose_file).pack(side="left")

        buttons = ttk.Frame(main)
        buttons.pack(fill="x", pady=8)
        ttk.Button(buttons, text="检查规范", command=self.check).pack(side="left")
        ttk.Button(buttons, text="自动修复", command=self.fix).pack(side="left", padx=6)
        ttk.Button(buttons, text="校验 Word", command=self.verify).pack(side="left")
        ttk.Button(buttons, text="打开输出目录", command=self.open_out).pack(side="right")

        options = ttk.Frame(main)
        options.pack(fill="x")
        ttk.Checkbutton(options, text="生成 Word 预览", variable=self.preview).pack(side="left")
        ttk.Checkbutton(options, text="带目录", variable=self.toc).pack(side="left", padx=8)
        ttk.Label(options, text="输出目录").pack(side="left", padx=(16, 4))
        ttk.Entry(options, textvariable=self.out_dir).pack(side="left", fill="x", expand=True)

        self.text = scrolledtext.ScrolledText(
            main, wrap="word", font=("Microsoft YaHei UI", 10)
        )
        self.text.pack(fill="both", expand=True, pady=8)

        ttk.Label(main, textvariable=self.status, foreground="#555").pack(fill="x")

    def choose_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="选择文件",
            filetypes=[("Markdown / Word", "*.md *.docx"), ("所有文件", "*.*")],
        )
        if selected:
            self.path.set(selected)
            self.status.set(Path(selected).name)

    def show(self, content: str) -> None:
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)

    def _file(self) -> Path | None:
        raw = self.path.get().strip()
        if not raw:
            messagebox.showwarning("提示", "先选择一个文件")
            return None
        path = Path(raw)
        if not path.is_file():
            messagebox.showwarning("提示", f"文件不存在：{path}")
            return None
        return path

    def check(self) -> None:
        path = self._file()
        if path is None:
            return
        if path.suffix.lower() != ".md":
            messagebox.showwarning("提示", "检查只支持 .md 文件")
            return
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            messagebox.showerror("错误", "文件不是 UTF-8 编码")
            return
        issues = check_text(text)
        self.show(format_issues(issues))
        self.status.set(f"检查完成：{len(issues)} 个问题")

    def fix(self) -> None:
        path = self._file()
        if path is None:
            return
        if path.suffix.lower() != ".md":
            messagebox.showwarning("提示", "自动修复只支持 .md 文件")
            return

        text = path.read_text(encoding="utf-8")
        fixed, changes = apply_fixes(text)
        if not changes:
            self.show("没有可自动修复的问题。")
            self.status.set("无需修复")
            return

        out = Path(self.out_dir.get())
        out.mkdir(parents=True, exist_ok=True)
        stem = path.stem
        fixed_path = out / f"{stem}.fixed.md"
        changes_path = out / f"{stem}.changes.json"
        diff_path = out / f"{stem}.diff.html"

        fixed_path.write_text(fixed, encoding="utf-8")
        write_changes_json(changes_path, path, changes)
        write_diff_html(diff_path, text, fixed, path.name, fixed_path.name)

        lines = [f"共修复 {len(changes)} 处", ""]
        for item in changes:
            lines.append(
                f"{item.line:>4}:{item.column:<3} {item.rule}  {item.before!r} -> {item.after!r}"
            )
        lines += ["", f"修复后：{fixed_path}", f"对比报告：{diff_path}"]

        preview_path = None
        if self.preview.get():
            preview_path = self._make_preview(fixed_path, out / f"{stem}.fixed.docx")
            if preview_path:
                lines.append(f"Word 预览：{preview_path}")

        self.show("\n".join(lines))
        self.status.set(f"已修复 {len(changes)} 处")

    def _make_preview(self, fixed_path: Path, docx_path: Path) -> Path | None:
        pandoc = find_pandoc()
        if pandoc is None:
            messagebox.showwarning(
                "提示",
                "找不到 pandoc。请设置 PANDOC 环境变量，或安装到 D:\\tools\\pandoc。",
            )
            return None
        command = [pandoc, str(fixed_path), "-o", str(docx_path)]
        if TEMPLATE.exists():
            command += ["--reference-doc", str(TEMPLATE)]
        if self.toc.get():
            command.append("--toc")
        try:
            subprocess.run(command, check=True, capture_output=True)
        except subprocess.CalledProcessError as error:
            messagebox.showerror("转换失败", error.stderr.decode("utf-8", "replace"))
            return None
        return docx_path

    def verify(self) -> None:
        path = self._file()
        if path is None:
            return
        if path.suffix.lower() != ".docx":
            messagebox.showwarning("提示", "校验只支持 .docx 文件")
            return
        issues = verify_docx(path)
        self.show(format_issues(issues))
        self.status.set(f"校验完成：{len(issues)} 个问题")

    def open_out(self) -> None:
        out = Path(self.out_dir.get())
        if not out.exists():
            messagebox.showinfo("提示", "输出目录还不存在，先运行一次自动修复")
            return
        os.startfile(out)


def main() -> None:
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
