import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import check_duplication as cd

ROOT = Path(__file__).parents[1]

ORIGINAL = '''
def total(items, tax):
    """Sum the prices and add tax."""
    result = 0
    for item in items:
        result += item["price"]
    return result * (1 + tax)
'''
RENAMED_COPY = '''
def grand_sum(items,   tax):
    # same logic, other name, other docstring and other formatting
    """Something else entirely."""
    result = 0
    for item in items :
        result  +=  item[ "price" ]
    return result * (1 + tax)
'''
DIFFERENT = '''
def total(items, tax):
    result = 0
    for item in items:
        result += item["price"]
    return result * (1 - tax)
'''


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cd.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()


class DetectionTest(Case):
    def test_finds_a_copy_even_when_renamed_and_reformatted(self):
        a, b = self.write("a.py", ORIGINAL), self.write("b.py", RENAMED_COPY)
        groups = cd.find_duplicates([a, b])
        self.assertEqual(len(groups), 1)
        self.assertEqual({item.name for item in groups[0]}, {"total", "grand_sum"})

    def test_different_logic_is_not_a_duplicate(self):
        self.assertEqual(cd.find_duplicates([self.write("a.py", ORIGINAL), self.write("b.py", DIFFERENT)]), [])

    def test_duplicates_inside_one_file_are_found(self):
        self.assertEqual(len(cd.find_duplicates([self.write("a.py", ORIGINAL + RENAMED_COPY)])), 1)

    def test_methods_are_compared_too(self):
        method = "class A:\n" + "\n".join("    " + line for line in ORIGINAL.splitlines()) + "\n"
        self.assertEqual(len(cd.find_duplicates([self.write("a.py", method), self.write("b.py", ORIGINAL)])), 1)

    def test_small_functions_are_ignored_unless_asked(self):
        small = "def one(x):\n    return x + 1\n"
        paths = [self.write("a.py", small), self.write("b.py", small)]
        self.assertEqual(cd.find_duplicates(paths), [])
        self.assertEqual(len(cd.find_duplicates(paths, min_lines=2)), 1)

    def test_repeated_constants_are_not_flagged(self):
        constants = 'STATES = frozenset({"draft", "active", "blocked", "done", "superseded"})\n'
        self.assertEqual(cd.find_duplicates([self.write("a.py", constants), self.write("b.py", constants)]), [])

    def test_directories_skip_virtualenvs_and_caches(self):
        self.write("src/a.py", ORIGINAL)
        self.write("src/.venv/lib/b.py", ORIGINAL)
        self.write("src/__pycache__/c.py", ORIGINAL)
        self.assertEqual(cd.find_duplicates([self.root / "src"]), [])

    def test_unparsable_files_are_skipped(self):
        self.assertEqual(cd.find_duplicates([self.write("a.py", "def broken(:\n"), self.write("b.py", ORIGINAL)]), [])


class AllowMarkerTest(Case):
    def declared(self, marker, where="before"):
        body = ORIGINAL.strip("\n")
        if where == "before":
            return f"{marker}\n{body}\n"
        header, rest = body.split("\n", 1)
        return f"{header}  {marker}\n{rest}\n"

    def test_marker_with_a_reason_allows_the_copy(self):
        paths = [self.write("a.py", ORIGINAL),
                 self.write("b.py", self.declared("# dup-ok: released as a single file, kept equal by a test"))]
        self.assertEqual(cd.find_duplicates(paths), [])

    def test_marker_on_the_def_line_allows_the_copy(self):
        paths = [self.write("a.py", ORIGINAL), self.write("b.py", self.declared("# dup-ok: reason", "same-line"))]
        self.assertEqual(cd.find_duplicates(paths), [])

    def test_marker_before_a_decorator_allows_the_copy(self):
        decorated = "# dup-ok: reason\n@staticmethod\n" + ORIGINAL.strip("\n") + "\n"
        paths = [self.write("a.py", ORIGINAL), self.write("b.py", decorated)]
        self.assertEqual(cd.find_duplicates(paths), [])

    def test_marker_without_a_reason_does_not_count(self):
        paths = [self.write("a.py", ORIGINAL), self.write("b.py", self.declared("# dup-ok:"))]
        self.assertEqual(len(cd.find_duplicates(paths)), 1)


class CommandLineTest(Case):
    def test_exit_codes(self):
        clean = self.write("clean.py", ORIGINAL)
        copy = self.write("copy.py", RENAMED_COPY)
        self.assertEqual(self.run_main(clean)[0], 0)
        self.assertEqual(self.run_main(clean, copy)[0], 1)
        code, _, error = self.run_main(self.root / "missing.py")
        self.assertEqual(code, 2)
        self.assertIn("not found", error)

    def test_report_names_every_location_and_the_rule(self):
        code, out, _ = self.run_main(self.write("a.py", ORIGINAL), self.write("b.py", RENAMED_COPY))
        self.assertEqual(code, 1)
        for expected in ("CONV-0001", "a.py:2  total", "b.py:2  grand_sum"):
            self.assertIn(expected, out)

    def test_json_output(self):
        _, out, _ = self.run_main("--json", self.write("a.py", ORIGINAL), self.write("b.py", RENAMED_COPY))
        data = json.loads(out)
        self.assertEqual(len(data), 1)
        self.assertEqual({item["name"] for item in data[0]}, {"total", "grand_sum"})


class RealWorldTest(Case):
    def test_a_fork_of_the_mcp_server_is_detected(self):
        fork = self.root / "mcp_server.py"
        shutil.copy(ROOT / "tools" / "specnative_mcp.py", fork)
        groups = cd.find_duplicates([ROOT / "tools" / "specnative_mcp.py", fork])
        names = {item.name for group in groups for item in group}
        self.assertGreater(len(groups), 40)
        self.assertTrue({"read_template", "init_project_guided", "suggest_next"} <= names)

    def test_the_framework_itself_has_no_duplicated_functions(self):
        """The same invariant the CI enforces."""
        groups = cd.find_duplicates([ROOT / "tools", ROOT / "install.py"])
        self.assertEqual(groups, [], cd.format_report(groups))


if __name__ == "__main__":
    unittest.main()
