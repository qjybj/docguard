"""Word COM oracle：用本机 Word 读取样式级字体/字号，交叉验证 StyleResolver。

只在 Windows + 已安装 Word 时运行；CI / Linux 会跳过。
"""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

from .probes import STYLE_DEFS

WORD_STYLE_ALIASES = {
    "Normal": ("正文", "Normal"),
    "Body Text": ("正文文本", "Body Text"),
    "First Paragraph": ("First Paragraph",),
    "Heading 1": ("标题 1", "Heading 1"),
    "Heading 2": ("标题 2", "Heading 2"),
    "Heading 3": ("标题 3", "Heading 3"),
    "Table Caption": ("Table Caption",),
    "Verbatim Char": ("Verbatim Char",),
}

BOUNDARIES = [
    "只在 Windows 且本机已安装 Word 时运行；CI / Linux 环境会跳过（报告里标注 skipped）。",
    "只核对样式级字体（拉丁字体 Font.Name、东亚字体 Font.NameFarEast）与字号，不核对行距。",
    "不覆盖 run 级直接格式、页眉页脚、表格边框、编号、字段与复杂文本框；这些不在本基准范围内。",
    "样式名按中文 Word 的内置名称 + 英文别名双查；其它语言版本的 Word 可能找不到内置样式。",
    "当 FidelityGate 的有效字体来自主题属性且 Word 显示的回退字体不同，会作为主题回退差异单列，不计入不一致。",
]

_PS_SCRIPT = r"""
param([string]$ManifestPath, [string]$OutPath)
$ErrorActionPreference = 'Stop'
$m = Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$word = $null
$doc = $null
try {
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $result = @{}
  foreach ($d in $m.docs) {
    $doc = $word.Documents.Open($d.path, $false, $true)
    $styles = @{}
    foreach ($s in $m.styles) {
      $wordStyle = $null
      foreach ($alias in $s.aliases) {
        try {
          $candidate = $doc.Styles.Item($alias)
          if ($candidate) { $wordStyle = $candidate; break }
        } catch { $wordStyle = $null }
      }
      if ($wordStyle) {
        $font = $wordStyle.Font
        $styles[$s.name] = @{
          name = $wordStyle.Name
          font = $font.Name
          east_asia = $font.NameFarEast
          size = $font.Size
        }
      } else {
        $styles[$s.name] = $null
      }
    }
    $result[$d.id] = $styles
    $doc.Close($false)
    $doc = $null
  }
  $json = $result | ConvertTo-Json -Depth 8
  [System.IO.File]::WriteAllText($OutPath, $json, (New-Object System.Text.UTF8Encoding($false)))
} finally {
  if ($doc) { try { $doc.Close($false) } catch {} }
  if ($word) { try { $word.Quit() } catch {} }
}
"""


def word_oracle_available() -> tuple[bool, str]:
    """检查 Word COM 是否可用的保守判断。"""
    if platform.system() != "Windows":
        return False, "不是 Windows 环境"
    if shutil.which("WINWORD.EXE"):
        return True, ""
    if Path(r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE").is_file():
        return True, ""
    if Path(r"C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE").is_file():
        return True, ""
    try:
        import winreg

        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(
                    root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\winword.exe"
                ) as key:
                    winreg.QueryValue(key, None)
                    return True, ""
            except OSError:
                continue
    except ImportError:
        pass
    return False, "未找到本机 Word"


def read_word_styles(docs: dict[str, Path], timeout: int = 300) -> dict:
    """打开一个 Word 进程依次读取多个 docx 的样式级字体/字号。"""
    manifest = {
        "docs": [{"id": key, "path": str(Path(value))} for key, value in docs.items()],
        "styles": [
            {"name": name, "aliases": list(WORD_STYLE_ALIASES[name])}
            for name, _script, _kind in STYLE_DEFS
        ],
    }
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        manifest_path = tmp_path / "manifest.json"
        out_path = tmp_path / "word-styles.json"
        script_path = tmp_path / "read-styles.ps1"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        script_path.write_text(_PS_SCRIPT, encoding="utf-8")
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script_path),
                "-ManifestPath",
                str(manifest_path),
                "-OutPath",
                str(out_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=timeout,
        )
        if proc.returncode != 0 or not out_path.is_file():
            detail = (proc.stderr or proc.stdout or "").strip()[:800]
            raise RuntimeError(f"Word COM 读取失败（退出码 {proc.returncode}）：{detail}")
        raw = out_path.read_text(encoding="utf-8-sig")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TypeError("Word COM 返回了意外的 JSON 结构")
    return data


def compare_word_oracle(measured_docs: dict[str, dict], word_docs: dict[str, dict]) -> dict:
    """比较 FidelityGate 的有效样式值与 Word 报告值（字体 / 字号）。"""
    mismatches: list[dict] = []
    notes: list[dict] = []
    matched = 0
    skipped = 0

    for doc_id, word_styles in word_docs.items():
        measured = measured_docs.get(doc_id, {})
        styles = measured.get("styles", {})
        for name, _script, _kind in STYLE_DEFS:
            word_style = (word_styles or {}).get(name)
            if not word_style:
                skipped += 1
                notes.append({"doc": doc_id, "style": name, "note": "Word 中未找到该样式"})
                continue
            item = styles.get(name)
            if not item or not item.get("present"):
                skipped += 1
                notes.append(
                    {
                        "doc": doc_id,
                        "style": name,
                        "note": (
                            "Word 把该样式作为内置样式提供，但 docx 的 styles.xml 中没有定义；"
                            "presence 不在字体/字号 oracle 比对范围"
                        ),
                    }
                )
                continue

            size = item.get("size", {})
            word_size = word_style.get("size")
            if isinstance(word_size, (int, float)) and word_size > 0:
                if size.get("value") is None or abs(float(size["value"]) - word_size) > 0.01:
                    mismatches.append(
                        {
                            "doc": doc_id,
                            "style": name,
                            "prop": "size",
                            "fidelitygate": size.get("value"),
                            "word": word_size,
                        }
                    )
                else:
                    matched += 1
            else:
                skipped += 1

            ascii_info = item.get("fonts", {}).get("ascii", {})
            word_font = (word_style.get("font") or "").strip()
            if word_font and ascii_info.get("value"):
                if str(ascii_info["value"]).strip() != word_font:
                    mismatches.append(
                        {
                            "doc": doc_id,
                            "style": name,
                            "prop": "ascii_font",
                            "fidelitygate": ascii_info.get("value"),
                            "word": word_font,
                        }
                    )
                else:
                    matched += 1
            else:
                skipped += 1

            east_info = item.get("fonts", {}).get("eastAsia", {})
            word_east = (word_style.get("east_asia") or "").strip()
            if word_east and east_info.get("value"):
                theme_dependent = bool(east_info.get("theme_attr")) or east_info.get(
                    "level"
                ) in {"doc_defaults", "missing"}
                if str(east_info["value"]).strip() == word_east:
                    matched += 1
                elif theme_dependent:
                    notes.append(
                        {
                            "doc": doc_id,
                            "style": name,
                            "note": (
                                f"主题/默认回退差异：FidelityGate={east_info.get('value')}，"
                                f"Word={word_east}"
                            ),
                        }
                    )
                else:
                    mismatches.append(
                        {
                            "doc": doc_id,
                            "style": name,
                            "prop": "east_asia_font",
                            "fidelitygate": east_info.get("value"),
                            "word": word_east,
                        }
                    )
            else:
                skipped += 1

    return {
        "summary": {
            "matched": matched,
            "mismatches": len(mismatches),
            "skipped": skipped,
            "notes": len(notes),
        },
        "mismatches": mismatches,
        "notes": notes,
    }


def run_word_oracle(docs: dict[str, Path], measurements: dict[str, dict]) -> dict:
    """对一批 docx 运行 Word COM oracle，返回报告片段。"""
    available, reason = word_oracle_available()
    if not available:
        return {
            "status": "skipped",
            "provider": "word-com",
            "reason": reason,
            "boundaries": BOUNDARIES,
        }
    try:
        word_docs = read_word_styles(docs)
    except Exception as exc:  # noqa: BLE001 - oracle 失败不应中断基准
        return {
            "status": "failed",
            "provider": "word-com",
            "reason": str(exc),
            "boundaries": BOUNDARIES,
        }
    comparison = compare_word_oracle(measurements, word_docs)
    return {
        "status": "ok",
        "provider": "word-com",
        "docs_checked": len(docs),
        "summary": comparison["summary"],
        "mismatches": comparison["mismatches"],
        "notes": comparison["notes"][:200],
        "boundaries": BOUNDARIES,
    }
