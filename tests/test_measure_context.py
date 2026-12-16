import asyncio
import importlib.util
import tempfile
import unittest
from pathlib import Path

from tools import measure_context

TEMPLATE = Path(__file__).parents[1] / "Template-Project-Agents-AI"


class EstimateTokensTest(unittest.TestCase):
    def test_uses_four_characters_per_token(self):
        self.assertEqual(measure_context.estimate_tokens(""), 0)
        self.assertEqual(measure_context.estimate_tokens("a" * 400), 100)

    def test_rounds_to_nearest_token(self):
        self.assertEqual(measure_context.estimate_tokens("a" * 6), 2)


class ServerArgsTest(unittest.TestCase):
    def test_script_path_is_one_argument(self):
        self.assertEqual(measure_context.server_args("tools/x.py"), ["tools/x.py"])

    def test_module_form_is_split(self):
        self.assertEqual(
            measure_context.server_args("-m specnative_pilot.mcp_server"),
            ["-m", "specnative_pilot.mcp_server"],
        )


class AgentsMdTest(unittest.TestCase):
    def test_missing_agents_md_is_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(measure_context.measure_agents_md(Path(tmp)))

    def test_measures_existing_agents_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "AGENTS.md").write_text("a" * 40, encoding="utf-8")
            self.assertEqual(measure_context.measure_agents_md(Path(tmp)), 10)


class ReportTest(unittest.TestCase):
    def make_report(self):
        return measure_context.build_report(
            tools=[("small", 10), ("big", 300), ("mid", 50)],
            prompts=2,
            prompt_tokens=40,
            resources=3,
            resource_tokens=60,
            snapshots={"no_initiative": 120},
            agents_md=500,
        )

    def test_totals_and_ranking(self):
        report = self.make_report()
        self.assertEqual(report["tools"]["count"], 3)
        self.assertEqual(report["tools"]["tokens"], 360)
        self.assertEqual(report["schema_total_tokens"], 460)
        self.assertEqual(report["tools"]["top5"][0], ("big", 300))

    def test_format_mentions_every_concept(self):
        text = measure_context.format_report(self.make_report(), server="s", repo="r")
        for expected in ("MCP SCHEMA TOTAL  ~460", "AGENTS.md         ~500",
                         "no_initiative", "big(300)"):
            self.assertIn(expected, text)

    def test_absent_agents_md_is_reported(self):
        report = self.make_report()
        report["agents_md_tokens"] = None
        text = measure_context.format_report(report, server="s", repo="r")
        self.assertIn("absent", text)


@unittest.skipUnless(importlib.util.find_spec("mcp"), "mcp package not installed")
class MeasureServerTest(unittest.TestCase):
    def test_measures_real_server_against_template(self):
        report = asyncio.run(
            measure_context.measure_server(str(measure_context.DEFAULT_SERVER), TEMPLATE)
        )
        self.assertGreater(report["tools"]["count"], 0)
        self.assertGreater(report["schema_total_tokens"], 0)
        self.assertIsInstance(report["context_snapshot_tokens"]["no_initiative"], int)
        self.assertIsNotNone(report["agents_md_tokens"])


if __name__ == "__main__":
    unittest.main()
