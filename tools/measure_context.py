#!/usr/bin/env python3
"""Measure the context cost an agent pays when it starts a SpecNative session.

It starts a SpecNative MCP server over stdio, reads its real schema
(tools, prompts, resources) and calls ``context_snapshot``. It also measures
the repository ``AGENTS.md``.

Tokens are estimated as characters / 4. There is no offline tokenizer, so the
figure is only valid to compare runs of this script, not as an exact count.

Usage:
    python3 tools/measure_context.py --repo Template-Project-Agents-AI
    python3 tools/measure_context.py --repo . --initiative my-initiative --json
    python3 tools/measure_context.py --repo . --server-args "--profile basic"
    python3 tools/measure_context.py --repo . --server "-m specnative_pilot.mcp_server"

Requires the ``mcp`` package (the same one the server needs).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shlex
import sys
from pathlib import Path
from typing import Any

CHARS_PER_TOKEN = 4
DEFAULT_SERVER = Path(__file__).with_name("specnative_mcp.py")


def estimate_tokens(text: str) -> int:
    """Estimate tokens as characters / 4 (comparison metric, not exact)."""
    return round(len(text) / CHARS_PER_TOKEN)


def server_args(server: str) -> list[str]:
    """Accept a script path or ``-m module`` and return interpreter args."""
    return server.split() if server.startswith("-m ") else [server]


def measure_agents_md(repo: Path) -> int | None:
    path = repo / "AGENTS.md"
    return estimate_tokens(path.read_text(encoding="utf-8")) if path.exists() else None


def build_report(
    *,
    tools: list[tuple[str, int]],
    prompts: int,
    prompt_tokens: int,
    resources: int,
    resource_tokens: int,
    snapshots: dict[str, int | str],
    agents_md: int | None,
) -> dict[str, Any]:
    """Assemble the report from already measured parts (pure, no I/O)."""
    ranked = sorted(tools, key=lambda item: -item[1])
    tool_tokens = sum(tokens for _, tokens in ranked)
    return {
        "tools": {"count": len(ranked), "tokens": tool_tokens, "top5": ranked[:5]},
        "prompts": {"count": prompts, "tokens": prompt_tokens},
        "resources": {"count": resources, "tokens": resource_tokens},
        "schema_total_tokens": tool_tokens + prompt_tokens + resource_tokens,
        "agents_md_tokens": agents_md,
        "context_snapshot_tokens": snapshots,
    }


def format_report(report: dict[str, Any], *, server: str, repo: str) -> str:
    lines = [
        f"server : {server}",
        f"repo   : {repo}",
        f"tools     {report['tools']['count']:>3}  ~{report['tools']['tokens']:>6} tok",
        f"prompts   {report['prompts']['count']:>3}  ~{report['prompts']['tokens']:>6} tok",
        f"resources {report['resources']['count']:>3}  ~{report['resources']['tokens']:>6} tok",
        f"MCP SCHEMA TOTAL  ~{report['schema_total_tokens']} tok  (paid on every connection)",
    ]
    agents = report["agents_md_tokens"]
    lines.append(f"AGENTS.md         ~{agents if agents is not None else 'absent'} tok")
    for label, value in report["context_snapshot_tokens"].items():
        lines.append(f"context_snapshot {label:<16} ~{value} tok")
    top = ", ".join(f"{name}({tokens})" for name, tokens in report["tools"]["top5"])
    lines.append(f"most expensive tools: {top}")
    return "\n".join(lines)


async def measure_server(
    server: str, repo: Path, initiative: str = "", extra_args: list[str] | None = None
) -> dict[str, Any]:
    """Start the MCP server over stdio and measure its real context cost."""
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError:
        sys.exit('mcp package not found. Install with: pip install "mcp>=1.0,<2.0"')

    def dump(item: Any) -> str:
        return item.model_dump_json(exclude_none=True)

    params = StdioServerParameters(
        command=sys.executable, args=[*server_args(server), "--repo", str(repo), *(extra_args or [])]
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            prompts = (await session.list_prompts()).prompts
            resources = list((await session.list_resources()).resources)
            try:
                resources += (await session.list_resource_templates()).resourceTemplates
            except Exception:  # noqa: BLE001 - older servers may not implement it
                pass

            snapshots: dict[str, int | str] = {}
            cases = {"no_initiative": {}}
            if initiative:
                cases["with_initiative"] = {"initiative": initiative}
            for label, arguments in cases.items():
                try:
                    result = await session.call_tool("context_snapshot", arguments)
                    text = "".join(c.text for c in result.content if hasattr(c, "text"))
                    snapshots[label] = estimate_tokens(text)
                except Exception as error:  # noqa: BLE001
                    snapshots[label] = f"error: {error}"

    return build_report(
        tools=[(tool.name, estimate_tokens(dump(tool))) for tool in tools],
        prompts=len(prompts),
        prompt_tokens=sum(estimate_tokens(dump(p)) for p in prompts),
        resources=len(resources),
        resource_tokens=sum(estimate_tokens(dump(r)) for r in resources),
        snapshots=snapshots,
        agents_md=measure_agents_md(repo),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", required=True, help="SpecNative repository to measure")
    parser.add_argument("--server", default=str(DEFAULT_SERVER),
                        help='MCP server script, or "-m module" (default: tools/specnative_mcp.py)')
    parser.add_argument("--initiative", default="", help="also measure context_snapshot(initiative)")
    parser.add_argument("--server-args", default="",
                        help='extra arguments for the server, e.g. "--profile basic"')
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    report = asyncio.run(measure_server(args.server, repo, args.initiative, shlex.split(args.server_args)))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_report(report, server=args.server, repo=str(repo)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
