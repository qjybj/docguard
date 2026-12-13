"""规则注册表：扫描 rules 包，收集每个模块导出的 RULES。

新增规则只需在 rules/ 下新建模块并导出 RULES 列表，
engine / cli / gui 都不必修改。
"""

from __future__ import annotations

import importlib
import pkgutil

from .base import Rule

SKIP = {"base", "registry"}


def load_rules(package_name: str = "docguard.rules") -> list[Rule]:
    """按模块名排序扫描包，返回全部规则实例。

    排序是为了让加载顺序稳定可复现；最终输出顺序仍由 check_text 按位置排序决定。
    """
    package = importlib.import_module(package_name)
    rules: list[Rule] = []
    owner: dict[str, str] = {}

    for info in sorted(pkgutil.iter_modules(package.__path__), key=lambda item: item.name):
        if info.name.startswith("_") or info.name in SKIP:
            continue
        module = importlib.import_module(f"{package_name}.{info.name}")
        for rule in getattr(module, "RULES", ()):
            if not rule.id:
                raise ValueError(f"{module.__name__} 里有规则没有 id")
            if rule.id in owner:
                raise ValueError(
                    f"规则编号重复：{rule.id}（{owner[rule.id]} 与 {module.__name__}）"
                )
            owner[rule.id] = module.__name__
            rules.append(rule)
    return rules