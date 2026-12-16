import asyncio
import importlib.util
import inspect
import io
import os
import re
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from tests.test_framework import load_mcp_module
from tools import measure_context

AGENTS = Path(__file__).parents[1] / "Template-Project-Agents-AI" / "AGENTS.md"


def load(*argv, env=None):
    """Load the server with the given command line and return (module, registrations)."""
    registered = []
    environment = {key: value for key, value in os.environ.items()
                   if key not in {"SPECNATIVE_PROFILE", "SPECNATIVE_ENABLE_WRITE_TOOLS"}}
    environment.update(env or {})
    with patch.object(sys, "argv", ["specnative_mcp.py", *argv]), patch.dict(os.environ, environment, clear=True):
        module = load_mcp_module(registered)
    return module, registered


def names(registered, kind):
    return {name for registered_kind, name in registered if registered_kind == kind}


class ProfileRegistrationTest(unittest.TestCase):
    def test_full_is_the_default_and_registers_everything(self):
        module, registered = load()
        self.assertEqual(module._ARGS.profile, "full")
        self.assertEqual(len(names(registered, "tool")), 34)
        self.assertEqual(len(names(registered, "prompt")), 12)

    def test_basic_registers_only_its_tools_and_prompts(self):
        module, registered = load("--profile", "basic")
        self.assertEqual(names(registered, "tool"), set(module.BASIC_TOOLS))
        self.assertEqual(names(registered, "prompt"), set(module.BASIC_PROMPTS))

    def test_resources_are_not_filtered(self):
        _, full = load()
        _, basic = load("--profile", "basic")
        self.assertEqual(names(basic, "resource"), names(full, "resource"))
        self.assertGreater(len(names(basic, "resource")), 0)

    def test_basic_is_a_subset_of_full(self):
        module, full = load()
        self.assertLessEqual(set(module.BASIC_TOOLS), names(full, "tool"))
        self.assertLessEqual(set(module.BASIC_PROMPTS), names(full, "prompt"))

    def test_profile_from_the_environment(self):
        module, registered = load(env={"SPECNATIVE_PROFILE": "basic"})
        self.assertEqual(module._ARGS.profile, "basic")
        self.assertEqual(len(names(registered, "tool")), len(module.BASIC_TOOLS))

    def test_unknown_profile_is_rejected(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            load("--profile", "nope")

    def test_write_tools_follow_their_own_flag_in_every_profile(self):
        for profile in ("full", "basic"):
            _, without = load("--profile", profile)
            self.assertFalse({"write_spec", "write_tasks"} & names(without, "tool"), profile)
            _, with_flag = load("--profile", profile, "--enable-write-tools")
            self.assertEqual({"write_spec", "write_tasks"} & names(with_flag, "tool"),
                             {"write_spec", "write_tasks"}, profile)


class BasicMatchesAgentsMdTest(unittest.TestCase):
    """AGENTS.md is the single source of what an agent is told to use."""

    @classmethod
    def setUpClass(cls):
        cls.module, registered = load()
        cls.tools, cls.prompts = names(registered, "tool"), names(registered, "prompt")
        cls.named = set(re.findall(r"`([a-z_]+)\(", AGENTS.read_text(encoding="utf-8")))

    def prompt_text(self, name):
        function = getattr(self.module, name)
        required = {key: "x" for key, value in inspect.signature(function).parameters.items()
                    if value.default is inspect._empty}
        return function(**required)

    def test_basic_prompts_are_the_ones_agents_md_names(self):
        self.assertEqual(set(self.module.BASIC_PROMPTS), self.named & self.prompts)

    def test_basic_tools_are_what_agents_md_and_its_prompts_use(self):
        used = self.named & self.tools
        for prompt in self.named & self.prompts:
            used |= set(re.findall(r"\b([a-z_]+)\(", self.prompt_text(prompt))) & self.tools
        self.assertEqual(set(self.module.BASIC_TOOLS), used,
                         "update BASIC_TOOLS or AGENTS.md so that they agree")


@unittest.skipUnless(importlib.util.find_spec("mcp"), "mcp package not installed")
class BasicIsCheaperTest(unittest.TestCase):
    def test_basic_schema_is_less_than_half_of_full(self):
        repo = AGENTS.parent
        server = str(measure_context.DEFAULT_SERVER)
        full = asyncio.run(measure_context.measure_server(server, repo))
        basic = asyncio.run(measure_context.measure_server(server, repo, extra_args=["--profile", "basic"]))
        self.assertEqual(full["tools"]["count"], 34)
        self.assertEqual(basic["tools"]["count"], 12)
        self.assertLess(basic["schema_total_tokens"], full["schema_total_tokens"] / 2)


if __name__ == "__main__":
    unittest.main()
