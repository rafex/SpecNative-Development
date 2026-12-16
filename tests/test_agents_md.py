import re
import unittest
from pathlib import Path

from tests.test_framework import load_mcp_module

TEMPLATE = Path(__file__).parents[1] / "Template-Project-Agents-AI"
AGENTS = TEMPLATE / "AGENTS.md"
MAX_TOKENS = 700


class TemplateAgentsMdTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = AGENTS.read_text(encoding="utf-8")
        cls.mcp = load_mcp_module()

    def test_fits_the_token_budget(self):
        self.assertLessEqual(round(len(self.text) / 4), MAX_TOKENS)

    def test_does_not_duplicate_the_mcp_schema(self):
        tables = [line for line in self.text.splitlines() if line.lstrip().startswith("|")]
        self.assertEqual(tables, [])

    def test_routes_to_the_full_mcp_reference_which_exists(self):
        self.assertIn(".specnative/MCP.md", self.text)
        self.assertTrue((TEMPLATE / ".specnative" / "MCP.md").is_file())

    def test_every_tool_it_names_exists_in_the_mcp(self):
        names = set(re.findall(r"`([a-z_]+)\(", self.text))
        self.assertIn("brief", names)
        missing = sorted(name for name in names if not callable(getattr(self.mcp, name, None)))
        self.assertEqual(missing, [])

    def test_starts_with_the_cheap_orientation(self):
        self.assertLess(self.text.index("`brief()`"), self.text.index("`context_snapshot("))

    def test_keeps_the_mandatory_states(self):
        for state in (
            "draft | active | blocked | done | superseded",
            "todo | in_progress | blocked | done",
            "proposed | accepted | deprecated | replaced",
            "idle | in_progress | blocked | waiting_handoff",
        ):
            self.assertIn(state, self.text)

    def test_mcp_md_still_documents_what_was_removed(self):
        reference = (TEMPLATE / ".specnative" / "MCP.md").read_text(encoding="utf-8")
        for name in ("java-hexagonal", "feature-rest-endpoint", "jwt-authentication",
                     "capture_backlog", "close_initiative", "health_check", "apply_archetype"):
            self.assertIn(name, reference)


if __name__ == "__main__":
    unittest.main()
