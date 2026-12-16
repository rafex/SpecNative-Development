import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_framework import load_mcp_module
from tools import measure_context, specnative

SPEC = '''```toml
artifact_type = "spec"
id = "SPEC-0001"
state = "draft"
```

## Resumen

Algo.
'''
TASKS = '''```toml
artifact_type = "task_file"
initiative = "demo"
spec_id = "SPEC-0001"
state = "todo"
```
'''
SESSION = """+++
[session]
state = "in_progress"
agent = "codex"
initiative = "demo"
task = "TASK-DEMO-0001"
intent = "Hacer algo."
last_updated = "2026-12-15T10:00:00Z"
+++

## Next steps

1. Probar.
"""


class Recorder:
    def __init__(self):
        self.registered = []

    def tool(self):
        return lambda function: self.registered.append(function.__name__) or function


class WriteToolFlagTest(unittest.TestCase):
    def test_write_tools_are_off_by_default(self):
        with patch.object(sys, "argv", ["specnative_mcp.py"]), patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SPECNATIVE_ENABLE_WRITE_TOOLS", None)
            self.assertFalse(load_mcp_module()._ARGS.enable_write_tools)

    def test_flag_enables_them(self):
        with patch.object(sys, "argv", ["specnative_mcp.py", "--enable-write-tools"]):
            self.assertTrue(load_mcp_module()._ARGS.enable_write_tools)

    def test_environment_variable_enables_them(self):
        with patch.object(sys, "argv", ["specnative_mcp.py"]), \
                patch.dict(os.environ, {"SPECNATIVE_ENABLE_WRITE_TOOLS": "1"}):
            self.assertTrue(load_mcp_module()._ARGS.enable_write_tools)

    def test_registration_exposes_exactly_the_two_write_tools(self):
        mcp = load_mcp_module()
        mcp.mcp = Recorder()
        mcp._register_write_tools()
        self.assertEqual(mcp.mcp.registered, ["write_spec", "write_tasks"])

    def test_main_is_an_entry_point(self):
        self.assertTrue(callable(load_mcp_module().main))


class WriteToolsTest(unittest.TestCase):
    def setUp(self):
        self.mcp = load_mcp_module()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "spec-native").mkdir()
        self.mcp.REPO = self.root
        self.mcp.SN = self.root / "spec-native"

    def spec_file(self, name="demo"):
        return self.root / "spec-native" / "specs" / name / "SPEC.md"

    def test_write_spec_creates_the_document(self):
        result = self.mcp.write_spec("demo", SPEC)
        self.assertIn("written", result)
        self.assertEqual(self.spec_file().read_text(encoding="utf-8"), SPEC.rstrip() + "\n")

    def test_write_spec_rejects_bad_names(self):
        for name in ("../escape", "Demo", "a/b", "", "demo_x", "-demo"):
            self.assertIn("Invalid initiative", self.mcp.write_spec(name, SPEC), name)
        self.assertFalse((self.root / "escape").exists())

    def test_write_spec_requires_spec_metadata_and_valid_state(self):
        self.assertIn("artifact_type", self.mcp.write_spec("demo", "# sin metadata"))
        self.assertIn("valid SpecNative state", self.mcp.write_spec("demo", SPEC.replace('"draft"', '"nope"')))
        self.assertFalse(self.spec_file().exists())

    def test_write_tasks_needs_the_spec_first(self):
        self.assertIn("before", self.mcp.write_tasks("demo", TASKS))

    def test_write_tasks_validates_metadata(self):
        self.mcp.write_spec("demo", SPEC)
        self.assertIn("task_file", self.mcp.write_tasks("demo", "# sin metadata"))
        self.assertIn("does not match", self.mcp.write_tasks("demo", TASKS.replace('"demo"', '"otro"')))

    def test_write_tasks_creates_the_document(self):
        self.mcp.write_spec("demo", SPEC)
        self.assertIn("written", self.mcp.write_tasks("demo", TASKS))
        written = (self.root / "spec-native" / "tasks" / "demo" / "TASKS.md").read_text(encoding="utf-8")
        self.assertEqual(written, TASKS.rstrip() + "\n")


class ResumeTest(unittest.TestCase):
    """resume() now shares _session_meta() with brief() and context_snapshot()."""

    def setUp(self):
        self.mcp = load_mcp_module()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sn = Path(tmp.name) / "spec-native"
        self.sn.mkdir()
        self.mcp.REPO = Path(tmp.name)
        self.mcp.SN = self.sn

    def test_without_session_file(self):
        self.assertIn("No SESSION.md", self.mcp.resume())

    def test_idle_session(self):
        (self.sn / "SESSION.md").write_text('+++\n[session]\nstate = "idle"\n+++\n', encoding="utf-8")
        self.assertIn("idle", self.mcp.resume())

    def test_active_session_reports_fields_and_sections(self):
        (self.sn / "SESSION.md").write_text(SESSION, encoding="utf-8")
        text = self.mcp.resume()
        for expected in ("State      : in_progress", "TASK-DEMO-0001", "Intent: Hacer algo.",
                         "── Next steps ──", "1. Probar.", "list_tasks(initiative='demo')"):
            self.assertIn(expected, text)


class NoDuplicatedDefinitionsTest(unittest.TestCase):
    """The MCP is released as a single file, so some values live in two files."""

    def test_states_match_the_cli(self):
        mcp = load_mcp_module()
        self.assertEqual(set(mcp.SPEC_STATES), set(specnative.SPEC_STATES))
        self.assertEqual(set(mcp.TASK_STATES), set(specnative.TASK_STATES))

    def test_token_estimate_matches_measure_context(self):
        mcp = load_mcp_module()
        for text in ("", "abc", "a" * 401, "áéíóú" * 37):
            self.assertEqual(mcp._est_tokens(text), measure_context.estimate_tokens(text))


if __name__ == "__main__":
    unittest.main()
