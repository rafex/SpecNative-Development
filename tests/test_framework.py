import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import specnative

import install


def load_mcp_module():
    """Load the MCP server with a minimal decorator stub for unit tests."""
    class FakeMCP:
        def __init__(self, *args, **kwargs):
            pass

        @staticmethod
        def tool(*args, **kwargs):
            return lambda function: function

        @staticmethod
        def resource(*args, **kwargs):
            return lambda function: function

        @staticmethod
        def prompt(*args, **kwargs):
            return lambda function: function

    mcp_module = types.ModuleType("mcp")
    server_module = types.ModuleType("mcp.server")
    fastmcp_module = types.ModuleType("mcp.server.fastmcp")
    fastmcp_module.FastMCP = FakeMCP
    previous = {name: sys.modules.get(name) for name in ("mcp", "mcp.server", "mcp.server.fastmcp")}
    sys.modules.update({"mcp": mcp_module, "mcp.server": server_module, "mcp.server.fastmcp": fastmcp_module})
    try:
        module_path = Path(__file__).parents[1] / "tools" / "specnative_mcp.py"
        spec = importlib.util.spec_from_file_location("specnative_mcp_test", module_path)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for name, module in previous.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


class FrameworkTests(unittest.TestCase):
    def test_template_validates(self):
        self.assertEqual(specnative.validate(), 0)

    def test_toml_parser_handles_commas_inside_strings(self):
        parsed = specnative.parse_simple_toml(
            'validation = ["login, logout walkthrough", "pytest tests/auth.py"]\n'
            'enabled = true\n'
        )
        self.assertEqual(
            parsed["validation"],
            ["login, logout walkthrough", "pytest tests/auth.py"],
        )
        self.assertTrue(parsed["enabled"])

    def test_board_derives_columns_from_state_and_dependencies(self):
        board = specnative.build_board()
        self.assertEqual(
            [task["id"] for task in board["columns"]["done"]],
            ["TASK-AUTH-0001"],
        )
        self.assertEqual(
            [task["id"] for task in board["columns"]["in_progress"]],
            ["TASK-AUTH-0002"],
        )
        self.assertEqual(
            [task["id"] for task in board["columns"]["waiting"]],
            ["TASK-AUTH-0003"],
        )
        self.assertIn("TASK-AUTH-0003", specnative.render_board_markdown(board))
        self.assertIn("flowchart LR", specnative.render_board_mermaid(board))

    def test_github_project_plan_is_dry_run_and_uses_task_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "github-project.toml"
            config.write_text(
                """[github_project]
project_id = \"PVT_test\"
owner = \"test-org\"

[status_map]
ready = \"Todo\"
in_progress = \"In Progress\"
blocked = \"Blocked\"
waiting = \"Todo\"
done = \"Done\"
""",
                encoding="utf-8",
            )
            plan = specnative.github_project_plan(config)

        self.assertEqual(plan["mode"], "dry_run")
        self.assertEqual(plan["project"]["project_id"], "PVT_test")
        self.assertEqual(plan["items"][0]["operation"], "upsert_draft_item")
        self.assertTrue(all(item["external_key"].startswith("TASK-") for item in plan["items"]))

    def test_backlog_capture_creates_intake_or_canonical_task(self):
        mcp = load_mcp_module()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            (target / "spec-native/specs/payments").mkdir(parents=True)
            (target / "spec-native/specs/payments/SPEC.md").write_text(
                """```toml
artifact_type = "spec"
id = "SPEC-PAY-0001"
state = "active"
owner = "payments"
created_at = "2026-01-01"
updated_at = "2026-01-01"
```
""",
                encoding="utf-8",
            )
            mcp.REPO = target
            mcp.SN = target / "spec-native"

            intake = mcp.capture_backlog_item("Investigar pagos", "Evaluar proveedores de pago.")
            task = mcp.capture_backlog_item(
                "Crear puerto de pagos",
                "Definir contrato para iniciar un pago.",
                initiative="payments",
                close_criteria="El contrato se compila y cubre el caso de inicio.",
                validation=["pytest tests/payments/test_port.py"],
            )

            self.assertIn("IDEA-0001", intake)
            self.assertIn("TASK-PAYMENTS-0001", task)
            self.assertIn("triaged", (target / "spec-native/intake/IDEAS.md").read_text(encoding="utf-8"))
            task_file = (target / "spec-native/tasks/payments/TASKS.md").read_text(encoding="utf-8")
            self.assertIn('spec_id = "SPEC-PAY-0001"', task_file)
            self.assertIn('priority = "p2"', task_file)

    def test_mcp_discovers_and_can_select_a_repository(self):
        mcp = load_mcp_module()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            (target / "spec-native").mkdir(parents=True)
            (target / "AGENTS.md").write_text("# Agent contract\n", encoding="utf-8")
            self.assertEqual(mcp._discover_repo(target / "spec-native"), target.resolve())
            self.assertIn(str(target), mcp.select_repository(str(target)))

    def test_migrate_local_mcp_removes_only_generated_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            server = target / ".specnative/specnative_mcp.py"
            server.parent.mkdir(parents=True)
            server.write_text("# SpecNative MCP Server\n", encoding="utf-8")
            (target / ".specnative/.venv").mkdir()
            codex = target / ".codex/config.toml"
            codex.parent.mkdir()
            codex.write_text('[mcp_servers.specnative]\ncommand = "old"\n\n[profiles.keep]\nname = "keep"\n', encoding="utf-8")
            install.migrate_local_mcp(target)
            self.assertFalse(server.exists())
            self.assertFalse((target / ".specnative/.venv").exists())
            self.assertIn("[profiles.keep]", codex.read_text(encoding="utf-8"))

    def test_context_artifacts_are_created_with_indexes(self):
        mcp = load_mcp_module()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            sn = target / "spec-native"
            sn.mkdir()
            (sn / "DECISIONS.md").write_text("# DECISIONS.md\n\n## Decisiones\n\n| ID | Estado | Título | Tags |\n| --- | --- | --- | --- |\n", encoding="utf-8")
            (sn / "ARCHITECTURE.md").write_text("# ARCHITECTURE.md\n\n## Componentes\n\n| ID | Estado | Componente | Tags |\n| --- | --- | --- | --- |\n", encoding="utf-8")
            (sn / "CONVENTIONS.md").write_text("# CONVENTIONS.md\n\n## Reglas\n\n| ID | Estado | Regla | Tags |\n| --- | --- | --- | --- |\n", encoding="utf-8")
            mcp.REPO = target
            mcp.SN = sn

            decision = mcp.log_decision("Usar puertos", "Necesitamos aislar proveedores.", "Usar puertos.", "Más adaptadores.", tags=["component/payments"])
            architecture = mcp.log_architecture("Puerto de pagos", "Aislar proveedores.", "Definir un puerto.", "Adaptadores explícitos.", related_decisions=["DEC-0001"])
            convention = mcp.log_convention("Tests del puerto", "Evitar regresiones.", "Cubrir contratos.", "Mayor tiempo de test.", related_architecture=["ARCH-0001"])

            self.assertIn("DEC-0001", decision)
            self.assertIn("ARCH-0001", architecture)
            self.assertIn("CONV-0001", convention)
            self.assertIn("DEC-0001", (sn / "DECISIONS.md").read_text(encoding="utf-8"))
            self.assertIn("ARCH-0001", (sn / "ARCHITECTURE.md").read_text(encoding="utf-8"))
            self.assertIn("CONV-0001", (sn / "CONVENTIONS.md").read_text(encoding="utf-8"))
            self.assertIn('related_decisions = ["DEC-0001"]', next((sn / "architecture").glob("ARCH-*.md")).read_text(encoding="utf-8"))

    def test_context_indexes_regenerate_template_tables_in_place(self):
        mcp = load_mcp_module()
        template = Path(__file__).parents[1] / "Template-Project-Agents-AI" / "spec-native"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            sn = target / "spec-native"
            sn.mkdir()
            for name in ("DECISIONS.md", "ARCHITECTURE.md", "CONVENTIONS.md"):
                (sn / name).write_text((template / name).read_text(encoding="utf-8"), encoding="utf-8")
            mcp.REPO = target
            mcp.SN = sn

            for number in (1, 2, 3):
                mcp.log_decision(f"Decision {number}", "Contexto.", "Decisión.", "Consecuencias.")
                mcp.log_architecture(f"Componente {number}", "Contexto.", "Diseño.", "Consecuencias.")
                mcp.log_convention(f"Regla {number}", "Contexto.", "Regla.", "Consecuencias.")

            for name, prefix, intro in (
                ("DECISIONS.md", "DEC", "El CLI o MCP regeneran esta sección"),
                ("ARCHITECTURE.md", "ARCH", "El CLI o MCP pueden generar esta sección"),
                ("CONVENTIONS.md", "CONV", "El CLI o MCP pueden generar esta sección"),
            ):
                content = (sn / name).read_text(encoding="utf-8")
                self.assertEqual(content.count("| ID | Estado |"), 1, name)
                self.assertEqual(content.count("| --- | --- | --- | --- |"), 1, name)
                self.assertLess(content.index(intro), content.index("| ID | Estado |"), name)
                for number in (1, 2, 3):
                    self.assertEqual(content.count(f"[{prefix}-000{number}]"), 1, name)

    def test_context_index_collapses_previously_duplicated_tables(self):
        mcp = load_mcp_module()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            sn = target / "spec-native"
            sn.mkdir()
            header = "| ID | Estado | Título | Tags |\n| --- | --- | --- | --- |\n"
            (sn / "DECISIONS.md").write_text(
                "# DECISIONS.md\n\n## Decisiones\n\nTexto guía.\n\n"
                + header
                + "\n"
                + header
                + "| [DEC-0001](./decisions/DEC-0001-old.md) | accepted | Old | - |\n",
                encoding="utf-8",
            )
            mcp.REPO = target
            mcp.SN = sn

            mcp.log_decision("Nueva", "Contexto.", "Decisión.", "Consecuencias.")

            content = (sn / "DECISIONS.md").read_text(encoding="utf-8")
            self.assertEqual(content.count("| ID | Estado |"), 1)
            self.assertIn("Texto guía.", content)
            self.assertNotIn("DEC-0001-old", content)
            self.assertIn("[DEC-0001](./decisions/DEC-0001-nueva.md)", content)

    def test_implement_prompt_requires_completion_evidence(self):
        mcp = load_mcp_module()
        prompt = mcp.implement_task("payments", "TASK-PAYMENTS-0001")
        self.assertIn("completion_evidence", prompt)

    def test_context_profile_contains_navigation_contract(self):
        required = {
            "spec-native/README.md",
            "spec-native/specs/README.md",
            "spec-native/tasks/README.md",
            "spec-native/workflows/README.md",
            "spec-native/workflows/IMPLEMENTATION.md",
            "spec-native/pipelines/README.md",
            ".specnative/SCHEMA.md",
        }
        self.assertTrue(required.issubset(set(install.PATHS_CONTEXT)))

    def test_team_profile_contains_work_management_assets(self):
        self.assertIn("spec-native/backlog/README.md", install.PATHS_SPEC)
        self.assertIn(
            ".specnative/integrations/github-project.toml.example",
            install.PATHS_TEAM,
        )

    def test_context_profile_contains_agent_skills(self):
        self.assertIn(".claude/skills/specnative-workflow/SKILL.md", install.PATHS_CONTEXT)
        self.assertIn(".codex/skills/specnative-workflow/SKILL.md", install.PATHS_CONTEXT)

    def test_command_manifest_generates_all_agent_adapters(self):
        result = subprocess.run(
            [sys.executable, "tools/sync_agent_commands.py", "--check"],
            cwd=Path(__file__).parents[1],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads(
            (Path(__file__).parents[1] / "Template-Project-Agents-AI/.specnative/commands.json").read_text(encoding="utf-8")
        )
        names = {command["name"] for command in manifest["commands"]}
        self.assertTrue({"spec-decision", "spec-plan", "spec-implement", "spec-review", "spec-close", "spec-context", "spec-architecture", "spec-convention"}.issubset(names))

    def test_global_opencode_configuration_is_merged_without_losing_existing_values(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            home = target / "home"
            config_path = home / ".config/opencode/opencode.json"
            config_path.parent.mkdir(parents=True)
            config_path.write_text(
                json.dumps(
                    {
                        "$schema": "custom-schema",
                        "provider": {"name": "existing"},
                        "command": {"custom-command": {"template": "keep me"}},
                    }
                ),
                encoding="utf-8",
            )
            created = []
            errors = []

            with patch.dict(install.os.environ, {"XDG_CONFIG_HOME": str(home / ".config")}), patch.object(
                install.Path, "home", return_value=home
            ), patch.object(install.shutil, "which", return_value=None):
                install.setup_global_mcp_configs(target / "runtime", created, errors)

            self.assertEqual(errors, [])
            merged = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(merged["$schema"], "custom-schema")
            self.assertEqual(merged["provider"], {"name": "existing"})
            self.assertEqual(merged["command"]["custom-command"]["template"], "keep me")
            self.assertEqual(merged["mcp"]["specnative"]["type"], "local")
            self.assertNotIn("servers", merged["mcp"])

    def test_global_opencode_migrates_legacy_servers_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            config_path = home / ".config/opencode/opencode.json"
            config_path.parent.mkdir(parents=True)
            config_path.write_text(json.dumps({"mcp": {"servers": {"specnative": {"type": "local"}}}}), encoding="utf-8")
            created, errors = [], []
            with patch.dict(install.os.environ, {"XDG_CONFIG_HOME": str(home / ".config")}), patch.object(
                install.Path, "home", return_value=home
            ), patch.object(install.shutil, "which", return_value=None):
                install.setup_global_mcp_configs(Path(directory) / "runtime", created, errors)
            merged = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertNotIn("servers", merged["mcp"])
            self.assertIn("specnative", merged["mcp"])

    def test_claude_desktop_is_skipped_when_not_installed(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            home.mkdir()
            created, errors = [], []
            with patch.dict(install.os.environ, {"XDG_CONFIG_HOME": str(home / ".config"), "APPDATA": str(home / "AppData")}), patch.object(
                install.Path, "home", return_value=home
            ), patch.object(install.shutil, "which", return_value=None):
                install.setup_global_mcp_configs(Path(directory) / "runtime", created, errors)
                desktop = install._claude_desktop_config()
            self.assertEqual(errors, [])
            self.assertFalse(desktop.exists())

    def test_doctor_reports_missing_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            home.mkdir()
            with patch.dict(install.os.environ, {"XDG_CONFIG_HOME": str(home / ".config"), "XDG_DATA_HOME": str(home / "data"), "LOCALAPPDATA": str(home / "data")}), patch.object(
                install.Path, "home", return_value=home
            ), patch.object(install.shutil, "which", return_value=None), patch.object(
                install, "global_runtime_root", return_value=home / "runtime"
            ), patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(install.doctor(), 1)

    def test_codex_configuration_receives_missing_managed_prompts(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            manifest = Path(__file__).parents[1] / "Template-Project-Agents-AI/.specnative/commands.json"
            (target / ".specnative").mkdir()
            (target / ".specnative/commands.json").write_bytes(manifest.read_bytes())
            codex_file = target / "codex.toml"
            codex_file.write_text(
                "[prompts.custom]\ndescription = \"Keep\"\nprompt = \"Keep me\"\n",
                encoding="utf-8",
            )

            created = []
            errors = []
            install.setup_agent_commands(target, created, errors)

            content = codex_file.read_text(encoding="utf-8")
            self.assertEqual(errors, [])
            self.assertIn("[prompts.custom]", content)
            self.assertIn("[prompts.spec-decision]", content)
            self.assertIn("[prompts.spec-architecture]", content)
            self.assertFalse((target / ".codex/config.toml").exists())

    def test_install_creates_clean_branch_and_context_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=target, check=True)
            (target / "README.md").write_text("# Existing project\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=target, check=True)
            subprocess.run(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "init"],
                cwd=target,
                check=True,
            )

            template_root = Path(__file__).parents[1] / "Template-Project-Agents-AI"

            def fake_download(url: str) -> bytes:
                if url.endswith("/specnative_mcp.py"):
                    return b"# test MCP asset\n"
                relative = url.split("/Template-Project-Agents-AI/", 1)[1]
                return (template_root / relative).read_bytes()

            with patch.object(install, "download_file", side_effect=fake_download):
                install.install(
                    target=target,
                    version="vtest",
                    profile="context",
                    include_examples=False,
                    branch="specnative/test",
                    force=False,
                )

            branch = subprocess.check_output(
                ["git", "branch", "--show-current"], cwd=target, text=True
            ).strip()
            self.assertEqual(branch, "specnative/test")
            self.assertTrue((target / "spec-native/README.md").exists())
            self.assertTrue((target / "spec-native/workflows/IMPLEMENTATION.md").exists())
            self.assertTrue((target / ".specnative/SCHEMA.md").exists())
            self.assertFalse((target / ".specnative/specnative_mcp.py").exists())
            self.assertTrue((target / ".claude/commands/spec-decision.md").exists())
            self.assertIn("[prompts.spec-decision]", (target / "codex.toml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
