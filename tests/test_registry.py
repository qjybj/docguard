import sys
import tempfile
import unittest
from pathlib import Path

from docguard.rules.registry import load_rules


class RegistryTest(unittest.TestCase):
    def test_loads_shipped_rules_with_unique_ids(self):
        rules = load_rules()
        ids = [rule.id for rule in rules]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue({"ZH-001", "ST-004"} <= set(ids))

    def test_new_module_is_picked_up_without_engine_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "plugpkg"
            package.mkdir()
            (package / "__init__.py").write_text("", encoding="utf-8")
            (package / "demo.py").write_text(
                "from docguard.model import Issue\n"
                "from docguard.rules.base import Rule\n"
                "\n"
                "class DemoRule(Rule):\n"
                "    id = 'ZZ-001'\n"
                "\n"
                "    def check(self, text):\n"
                "        return [Issue(self.id, 1, 1, 'demo')]\n"
                "\n"
                "RULES = [DemoRule()]\n",
                encoding="utf-8",
            )
            sys.path.insert(0, tmp)
            try:
                rules = load_rules("plugpkg")
            finally:
                sys.path.remove(tmp)
        self.assertEqual([rule.id for rule in rules], ["ZZ-001"])