import tempfile
import unittest
from pathlib import Path

from tests.test_framework import load_mcp_module


class ArtifactSlugTest(unittest.TestCase):
    def setUp(self):
        self.mcp = load_mcp_module()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sn = Path(tmp.name) / "spec-native"
        self.sn.mkdir()
        (self.sn / "CONVENTIONS.md").write_text(
            "# CONVENTIONS.md\n\n## Reglas\n\n| ID | Estado | Regla | Tags |\n| --- | --- | --- | --- |\n",
            encoding="utf-8",
        )
        self.mcp.REPO = Path(tmp.name)
        self.mcp.SN = self.sn

    def file_name(self, title: str) -> str:
        self.mcp.log_convention(title, "Por qué.", "Qué.", "Qué cambia.")
        return next((self.sn / "conventions").glob("CONV-*.md")).name

    def test_accents_are_transliterated_not_dropped(self):
        self.assertEqual(self.file_name("No duplicar código"), "CONV-0001-no-duplicar-codigo.md")

    def test_enye_and_diaeresis(self):
        self.assertEqual(self.file_name("Año de güe"), "CONV-0001-ano-de-gue.md")

    def test_long_titles_are_cut_on_a_whole_word(self):
        name = self.file_name("No duplicar código: reutilizar, o crear el mecanismo para compartirlo")
        self.assertEqual(name, "CONV-0001-no-duplicar-codigo-reutilizar-o-crear-el.md")

    def test_title_without_ascii_falls_back_to_the_doctype(self):
        self.assertEqual(self.file_name("¿¡!?"), "CONV-0001-convention.md")


if __name__ == "__main__":
    unittest.main()
