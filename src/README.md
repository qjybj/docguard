# src

FidelityGate 的源码目录。

```text
src/fidelitygate/
├─ cli.py            check / fix / verify / repair-plan / template-check / template-fix
├─ engine.py         Markdown 规则调度
├─ fix.py            L1 修复与 diff
├─ verify.py         docx 保真校验 + 根因/来源归因（ValueSource）
├─ repair.py         根因压缩为最小修复动作
├─ template.py       reference.docx 转换契约体检与模板加固
├─ docx_style.py     主题字体、docDefaults、basedOn 继承解析
├─ pandoc.py         pandoc 三级查找
├─ gui.py            Tkinter 薄界面
└─ rules/            ZH（排版）/ ST（结构）
```

测试在仓库根目录的 `tests/`，运行：

```powershell
pytest -q
ruff check src tests scripts
```
