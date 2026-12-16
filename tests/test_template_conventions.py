import subprocess
import sys
import unittest
from pathlib import Path

import install

TEMPLATE = Path(__file__).parents[1] / "Template-Project-Agents-AI"
CONVENTIONS = TEMPLATE / "spec-native" / "conventions"


class TemplateConventionsTest(unittest.TestCase):
    def shipped(self):
        return sorted(path.name for path in CONVENTIONS.glob("CONV-*.md"))

    def test_the_no_duplication_rule_ships_with_the_template(self):
        self.assertTrue(any(name.startswith("CONV-0001-no-duplicar-codigo") for name in self.shipped()))

    def test_every_shipped_convention_is_installed(self):
        installed = set(install.PATHS_CONTEXT)
        for name in self.shipped():
            self.assertIn(f"spec-native/conventions/{name}", installed)

    def test_every_shipped_convention_is_indexed_once(self):
        index = (TEMPLATE / "spec-native" / "CONVENTIONS.md").read_text(encoding="utf-8")
        self.assertEqual(index.count("| ID | Estado |"), 1)
        for name in self.shipped():
            self.assertEqual(index.count(f"./conventions/{name}"), 1)

    def test_rule_states_the_reuse_order(self):
        text = next(CONVENTIONS.glob("CONV-0001-*.md")).read_text(encoding="utf-8")
        for expected in ("Está prohibido copiar y pegar", "paquete importable", "artefacto de release",
                         "se crea antes que la funcionalidad"):
            self.assertIn(expected, text)

    def test_template_still_validates(self):
        script = Path(__file__).parents[1] / "tools" / "specnative.py"
        result = subprocess.run([sys.executable, str(script), "validate", "--target", str(TEMPLATE)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
