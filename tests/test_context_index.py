import tempfile
import unittest
from pathlib import Path

from tests.test_framework import load_mcp_module

TEMPLATE = Path(__file__).parents[1] / "Template-Project-Agents-AI" / "spec-native"
TABLE_HEADER = "| ID | Estado |"


class ContextIndexTest(unittest.TestCase):
    """The indexes must keep a single table when guidance text precedes it."""

    def setUp(self):
        self.mcp = load_mcp_module()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sn = Path(tmp.name) / "spec-native"
        self.sn.mkdir()
        for name in ("CONVENTIONS.md", "DECISIONS.md", "ARCHITECTURE.md"):
            # The real template documents, not a simplified fixture.
            (self.sn / name).write_text((TEMPLATE / name).read_text(encoding="utf-8"), encoding="utf-8")
        self.mcp.REPO = Path(tmp.name)
        self.mcp.SN = self.sn

    def read(self, name):
        return (self.sn / name).read_text(encoding="utf-8")

    def test_template_conventions_keep_one_table_after_several_refreshes(self):
        for number in range(3):
            self.mcp.log_convention(f"Regla {number}", "Porque.", "Hacer.", "Ninguna.")
        text = self.read("CONVENTIONS.md")
        self.assertEqual(text.count(TABLE_HEADER), 1)
        for number in range(3):
            self.assertIn(f"Regla {number}", text)

    def test_template_decisions_keep_one_table(self):
        self.mcp.log_decision("Uno", "c", "d", "e")
        self.mcp.log_decision("Dos", "c", "d", "e")
        text = self.read("DECISIONS.md")
        self.assertEqual(text.count(TABLE_HEADER), 1)
        self.assertIn("Dos", text)

    def test_guidance_text_is_preserved(self):
        self.mcp.log_convention("Regla", "Porque.", "Hacer.", "Ninguna.")
        self.assertIn("El CLI o MCP pueden generar esta sección", self.read("CONVENTIONS.md"))

    def test_architecture_index_keeps_one_table(self):
        self.mcp.log_architecture("Componente", "c", "d", "e")
        self.assertEqual(self.read("ARCHITECTURE.md").count(TABLE_HEADER), 1)


if __name__ == "__main__":
    unittest.main()
