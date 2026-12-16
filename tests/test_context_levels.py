import tempfile
import unittest
from pathlib import Path

from tests.test_framework import load_mcp_module

SESSION_ACTIVE = """+++
[session]
state = "in_progress"
agent = "codex"
initiative = "big"
task = "TASK-BIG-0031"
intent = "Terminar el modulo de pagos."
last_updated = "2026-12-15T10:00:00Z"
+++

# Active Session

## Next steps

1. Escribir la prueba.
2. Cerrar la tarea.
"""


def tokens(text: str) -> int:
    return round(len(text) / 4)


def build_repo(directory: str, *, session: str = "", done: int = 30, active: int = 5) -> Path:
    root = Path(directory)
    sn = root / "spec-native"
    for sub in ("specs/big", "tasks/big"):
        (sn / sub).mkdir(parents=True)
    (sn / "PRODUCT.md").write_text(
        "# PRODUCT.md\n\nPlataforma de pagos para comercios pequenos.\n\n## Detalle\n" + "linea de producto\n" * 400,
        encoding="utf-8",
    )
    for name in ("ARCHITECTURE", "STACK", "DECISIONS", "ROADMAP"):
        (sn / f"{name}.md").write_text(f"# {name}.md\n\n" + f"contenido de {name}\n" * 300, encoding="utf-8")
    (sn / "SESSION.md").write_text(session or "+++\n[session]\nstate = \"idle\"\n+++\n", encoding="utf-8")
    (sn / "specs/big/SPEC.md").write_text(
        '```toml\nid = "SPEC-BIG"\nstate = "active"\n```\n\n'
        "## Resumen\n\nConstruir pagos.\n\n"
        "## Problema\n\n" + "texto largo del problema\n" * 500 +
        "\n## Criterios de aceptación\n\nDado X cuando Y entonces Z.\n",
        encoding="utf-8",
    )
    blocks = ['```toml\nartifact_type = "task_file"\ninitiative = "big"\n```\n']
    for number in range(1, done + active + 1):
        state = "done" if number <= done else "todo"
        blocks.append(
            f"### TASK-BIG-{number:04d} - Tarea numero {number}\n\n```toml\n"
            f'id = "TASK-BIG-{number:04d}"\ntitle = "Tarea numero {number}"\nstate = "{state}"\n'
            f'priority = "p1"\ndependencies = []\nclose_criteria = "Criterio {number}"\n```\n'
        )
    (sn / "tasks/big/TASKS.md").write_text("\n".join(blocks), encoding="utf-8")
    (root / "AGENTS.md").write_text("# AGENTS.md\n", encoding="utf-8")
    return root


class Fixture(unittest.TestCase):
    def setUp(self):
        self.mcp = load_mcp_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def use(self, **kwargs) -> Path:
        root = build_repo(self.tmp.name, **kwargs)
        self.mcp.REPO = root
        self.mcp.SN = root / "spec-native"
        return root


class HelpersTest(unittest.TestCase):
    def setUp(self):
        self.mcp = load_mcp_module()

    def test_clip_keeps_short_text_untouched(self):
        self.assertEqual(self.mcp._clip("hola", 50, "read_x()"), "hola")

    def test_clip_respects_limit_and_names_the_pointer(self):
        clipped = self.mcp._clip("linea\n" * 1000, 40, "read_spec('x')")
        self.assertLessEqual(tokens(clipped), 40)
        self.assertIn("read_spec('x')", clipped)

    def test_allocate_serves_small_requests_and_shares_the_rest(self):
        grants = self.mcp._allocate([10, 1000, 1000], 210)
        self.assertEqual(grants[0], 10)
        self.assertEqual(grants[1], grants[2])
        self.assertLessEqual(sum(grants), 210)

    def test_allocate_never_exceeds_total_or_request(self):
        for wants, total in (([5, 5], 100), ([500, 500, 500], 90), ([0, 100], 50), ([], 10)):
            grants = self.mcp._allocate(wants, total)
            self.assertLessEqual(sum(grants), max(total, 0))
            self.assertTrue(all(grant <= want for grant, want in zip(grants, wants)))


class BriefTest(Fixture):
    def test_brief_fits_its_budget_on_a_large_repo(self):
        self.use(session=SESSION_ACTIVE)
        text = self.mcp.brief()
        self.assertLessEqual(tokens(text), 400)

    def test_brief_reports_session_board_and_product(self):
        self.use(session=SESSION_ACTIVE)
        text = self.mcp.brief()
        self.assertIn("Plataforma de pagos", text)
        self.assertIn("in_progress · big · TASK-BIG-0031", text)
        self.assertIn("ready:5", text)
        self.assertIn("done:30", text)
        self.assertIn("big(active)", text)

    def test_brief_reports_idle_session(self):
        self.use()
        self.assertIn("Session: idle", self.mcp.brief())

    def test_brief_does_not_dump_spec_or_task_bodies(self):
        self.use()
        text = self.mcp.brief()
        self.assertNotIn("texto largo del problema", text)
        self.assertNotIn("Criterio 31", text)


class SnapshotTest(Fixture):
    def test_default_snapshot_fits_default_budget(self):
        self.use(session=SESSION_ACTIVE)
        text = self.mcp.context_snapshot("big")
        self.assertLessEqual(tokens(text), self.mcp.DEFAULT_SNAPSHOT_BUDGET)

    def test_custom_budget_is_respected(self):
        self.use()
        for budget in (1000, 2500):
            self.assertLessEqual(tokens(self.mcp.context_snapshot("big", budget_tokens=budget)), budget)

    def test_tiny_budget_is_floored_instead_of_failing(self):
        self.use()
        text = self.mcp.context_snapshot("big", budget_tokens=10)
        self.assertLessEqual(tokens(text), 600)
        self.assertIn("SpecNative Context Snapshot", text)

    def test_clipped_parts_say_how_to_read_more(self):
        self.use()
        text = self.mcp.context_snapshot("big")
        self.assertIn("Clipped to fit the budget", text)
        self.assertIn("read_context('product')", text)
        self.assertIn("read_context('roadmap')", text)

    def test_many_active_tasks_are_clipped_with_a_pointer(self):
        self.use(done=0, active=400)
        text = self.mcp.context_snapshot("big")
        self.assertLessEqual(tokens(text), self.mcp.DEFAULT_SNAPSHOT_BUDGET)
        self.assertIn("400 active, 0 done", text)
        self.assertIn("list_tasks('big')", text)

    def test_spec_keeps_summary_and_acceptance_and_names_other_sections(self):
        self.use()
        text = self.mcp.context_snapshot("big", budget_tokens=6000)
        self.assertIn("Construir pagos.", text)
        self.assertIn("Dado X cuando Y entonces Z.", text)
        self.assertIn("Other sections (not loaded): Problema", text)

    def test_tasks_list_active_and_only_count_done(self):
        self.use()
        text = self.mcp.context_snapshot("big", budget_tokens=6000)
        self.assertIn("5 active, 30 done", text)
        self.assertIn("TASK-BIG-0031", text)
        self.assertNotIn("TASK-BIG-0001 ", text)

    def test_session_is_always_included(self):
        self.use(session=SESSION_ACTIVE)
        text = self.mcp.context_snapshot("big")
        self.assertIn("task=TASK-BIG-0031", text)
        self.assertIn("Escribir la prueba.", text)

    def test_without_initiative_there_is_no_spec_or_tasks_section(self):
        self.use()
        text = self.mcp.context_snapshot()
        self.assertNotIn("## SPEC", text)
        self.assertNotIn("## TASKS", text)

    def test_unknown_initiative_does_not_fail(self):
        self.use()
        text = self.mcp.context_snapshot("does-not-exist")
        self.assertIn("spec not found", text)
        self.assertIn("(no tasks)", text)

    def test_full_keeps_the_legacy_unbounded_dump(self):
        self.use()
        text = self.mcp.context_snapshot("big", full=True)
        self.assertGreater(tokens(text), self.mcp.DEFAULT_SNAPSHOT_BUDGET)
        self.assertIn("texto largo del problema", text)
        self.assertIn("TASK-BIG-0001", text)
        self.assertNotIn("Clipped to fit the budget", text)

    def test_small_repo_is_not_clipped(self):
        root = self.use()
        for name in ("PRODUCT", "ARCHITECTURE", "STACK", "DECISIONS", "ROADMAP"):
            (root / "spec-native" / f"{name}.md").write_text(f"# {name}\n\ncorto\n", encoding="utf-8")
        text = self.mcp.context_snapshot()
        self.assertNotIn("Clipped to fit the budget", text)
        self.assertIn("corto", text)


if __name__ == "__main__":
    unittest.main()
