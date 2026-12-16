import json
import tempfile
import unittest
from pathlib import Path

from tests.test_framework import load_mcp_module

TASKS = '''```toml
artifact_type = "task_file"
initiative = "demo"
spec_id = "SPEC-9"
```

### TASK-DEMO-0001 - Primera

```toml
id = "TASK-DEMO-0001"
title = "Primera"
state = "done"
priority = "p0"
dependencies = []
completion_evidence = ["una evidencia larga"]
```

### TASK-DEMO-0002 - Segunda

```toml
id = "TASK-DEMO-0002"
title = "Segunda"
state = "todo"
priority = "p1"
dependencies = ["TASK-DEMO-0001"]
```
'''

DECISION = '''```toml
id = "DEC-0001"
title = "Usar SQLite"
status = "accepted"
tags = ["sqlite"]
related_specs = ["SPEC-9"]
```

# DEC-0001
'''


class ExportIndexTest(unittest.TestCase):
    def setUp(self):
        self.mcp = load_mcp_module()
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        sn = root / "spec-native"
        for sub in ("specs/demo", "tasks/demo", "decisions"):
            (sn / sub).mkdir(parents=True)
        (sn / "specs/demo/SPEC.md").write_text('```toml\nid = "SPEC-9"\nstate = "active"\n```\n', encoding="utf-8")
        (sn / "tasks/demo/TASKS.md").write_text(TASKS, encoding="utf-8")
        (sn / "decisions/DEC-0001-usar-sqlite.md").write_text(DECISION, encoding="utf-8")
        self.mcp.REPO, self.mcp.SN = root, sn

    def export(self, detailed=True):
        return json.loads(self.mcp.export_index(detailed=detailed))

    def test_default_output_is_exactly_what_it_was(self):
        data = self.export(detailed=False)
        self.assertEqual(set(data), {"specs", "task_files"})

    def test_existing_keys_are_unchanged(self):
        data = self.export()
        self.assertEqual(data["specs"][0]["id"], "SPEC-9")
        self.assertEqual(data["specs"][0]["_path"], "spec-native/specs/demo/SPEC.md")
        self.assertEqual(data["task_files"][0]["initiative"], "demo")

    def test_tasks_carry_initiative_source_and_dependencies(self):
        tasks = {task["id"]: task for task in self.export()["tasks"]}
        self.assertEqual(set(tasks), {"TASK-DEMO-0001", "TASK-DEMO-0002"})
        second = tasks["TASK-DEMO-0002"]
        self.assertEqual(second["dependencies"], ["TASK-DEMO-0001"])
        self.assertEqual(second["initiative"], "demo")
        self.assertEqual(second["source"], "spec-native/tasks/demo/TASKS.md")
        self.assertEqual(second["state"], "todo")

    def test_long_text_fields_are_left_out(self):
        for task in self.export()["tasks"]:
            self.assertFalse({"completion_evidence", "close_criteria", "validation"} & set(task))

    def test_decisions_carry_metadata_and_path(self):
        decision = self.export()["decisions"][0]
        self.assertEqual((decision["id"], decision["status"]), ("DEC-0001", "accepted"))
        self.assertEqual(decision["_path"], "spec-native/decisions/DEC-0001-usar-sqlite.md")

    def test_a_repo_without_tasks_or_decisions_exports_empty_lists(self):
        for path in (self.mcp.SN / "tasks/demo/TASKS.md", self.mcp.SN / "decisions/DEC-0001-usar-sqlite.md"):
            path.unlink()
        data = self.export()
        self.assertEqual((data["tasks"], data["decisions"]), ([], []))


if __name__ == "__main__":
    unittest.main()
