#!/usr/bin/env python3
"""Fail when the same function body appears more than once (CONV-0001).

Functions are compared by their syntax tree, so a copy is found even if its
name, comments, docstring or formatting changed. Only functions of at least
--min-lines lines are compared: tiny helpers repeat by accident, and the rule
allows repeating small *values*, never logic.

An intentional copy is declared with a comment on the line before the function
(or on its ``def`` line), and the reason is required:

    # dup-ok: released as a single file, kept equal by tests/test_x.py
    def helper(): ...

Usage:
    python3 tools/check_duplication.py tools install.py
    python3 tools/check_duplication.py --min-lines 8 --json src other-repo/src

Exit status: 0 when nothing is duplicated, 1 when it is, 2 on bad input.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Iterator, NamedTuple

DEFAULT_MIN_LINES = 6
SKIPPED_DIRECTORIES = {".git", ".venv", "venv", "__pycache__", "node_modules", "build", "dist", ".pytest_cache"}
ALLOW_MARKER = re.compile(r"#\s*dup-ok:\s*\S")


class Function(NamedTuple):
    path: str
    name: str
    line: int
    lines: int
    fingerprint: str


def python_files(paths: list[Path]) -> Iterator[Path]:
    for root in paths:
        if root.is_file():
            yield root
        else:
            yield from (
                path for path in sorted(root.rglob("*.py"))
                if not SKIPPED_DIRECTORIES.intersection(path.relative_to(root).parts)
            )


def fingerprint(node: ast.AST) -> str:
    """Hash a function without its name, docstring or source positions."""
    clone = ast.parse(ast.unparse(node)).body[0]
    assert isinstance(clone, (ast.FunctionDef, ast.AsyncFunctionDef))
    clone.name = "_"
    if clone.body and isinstance(clone.body[0], ast.Expr) and isinstance(getattr(clone.body[0], "value", None), ast.Constant) \
            and isinstance(clone.body[0].value.value, str):
        clone.body = clone.body[1:] or [ast.Pass()]
    return hashlib.sha1(ast.dump(clone, include_attributes=False).encode()).hexdigest()


def is_allowed(node: ast.AST, source_lines: list[str]) -> bool:
    first = min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))])
    window = source_lines[max(first - 2, 0):node.lineno]
    return any(ALLOW_MARKER.search(line) for line in window)


def functions_in(path: Path, min_lines: int) -> list[Function]:
    text = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    source_lines = text.splitlines()
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        size = (node.end_lineno or node.lineno) - node.lineno + 1
        if size < min_lines or is_allowed(node, source_lines):
            continue
        found.append(Function(str(path), node.name, node.lineno, size, fingerprint(node)))
    return found


def find_duplicates(paths: list[Path], min_lines: int = DEFAULT_MIN_LINES) -> list[list[Function]]:
    """Return the groups of two or more identical functions, largest first."""
    groups: dict[str, list[Function]] = defaultdict(list)
    for path in python_files(paths):
        for function in functions_in(path, min_lines):
            groups[function.fingerprint].append(function)
    duplicated = [sorted(group) for group in groups.values() if len(group) > 1]
    return sorted(duplicated, key=lambda group: (-group[0].lines, group[0].path, group[0].line))


def format_report(groups: list[list[Function]]) -> str:
    if not groups:
        return "No duplicated functions."
    lines = [f"{len(groups)} duplicated function(s) — reuse one, or share it (CONV-0001):"]
    for group in groups:
        lines.append(f"\n  {group[0].lines} lines")
        lines += [f"    {item.path}:{item.line}  {item.name}" for item in group]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+", type=Path, help="files or directories to compare together")
    parser.add_argument("--min-lines", type=int, default=DEFAULT_MIN_LINES,
                        help=f"smallest function to compare (default {DEFAULT_MIN_LINES})")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)

    missing = [str(path) for path in args.paths if not path.exists()]
    if missing:
        print(f"not found: {', '.join(missing)}", file=sys.stderr)
        return 2
    groups = find_duplicates(args.paths, args.min_lines)
    if args.json:
        print(json.dumps([[item._asdict() for item in group] for group in groups], indent=2))
    else:
        print(format_report(groups))
    return 1 if groups else 0


if __name__ == "__main__":
    raise SystemExit(main())
