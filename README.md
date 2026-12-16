![SpecNative Development Logo](./docs/assets/specnative-logo.svg)

# SpecNative Development

Repository-structured, specification-first development for AI agents and humans.

**[Website](https://specnative-d.rafex.io) · [AI Agent Guide](https://specnative-d.rafex.io/ai/) · [Template](./Template-Project-Agents-AI) · [Releases](https://github.com/rafex/SpecNative-Development/releases)**

---

## What is SpecNative Development

SpecNative is a development model where specifications, architecture rules, conventions, and decisions live in stable repository files so agents can plan and implement work with less runtime ambiguity.

**The repository is the context system. Prompts are thin triggers, not project manuals.**

```
prompt → select spec  (not: explain project from scratch)
```

Instead of rebuilding project context in every session, the repository encodes it once and the agent navigates it deterministically.

## Use SpecNative

Use one short entry point for any request:

```text
/spec <request>                 # Claude Code
spec <request>                  # OpenCode and Codex prompt
specnative(request)             # MCP prompt
```

The workflow reads the repository contract, checks active work, and routes to
the smallest correct action: initiative, backlog, implementation, decision,
review, handoff, or closure. Skills installed with the template make this
workflow available to Claude Code and OpenCode; Codex also receives matching
project prompts.

For focused work, use the native commands installed for Claude Code, OpenCode,
and Codex:

```text
spec-backlog [request]             # Show the board or capture work
spec-decision <decision>           # Review and record a durable trade-off
spec-plan <initiative>             # Derive verifiable tasks from a spec
spec-implement <initiative> <task> # Implement with completion evidence
spec-review <initiative>           # Check acceptance criteria
spec-close <initiative>            # Close with traceability
spec-context <tag|artifact-id>     # Load only relevant DEC/ARCH/CONV context
spec-architecture <change>         # Record an ARCH artifact
spec-convention <rule>              # Record a CONV artifact
```

`spec-backlog-add` remains as a compatibility alias. The command definitions
live in `.specnative/commands.json`; generated adapters keep Claude, OpenCode,
and Codex aligned.

---

## Quick Start

**Current Release:** [v0.10.2](https://github.com/rafex/SpecNative-Development/releases/tag/v0.10.2) <!-- CURRENT_RELEASE -->

### Install into an existing repository

Download and run in one step:

```bash
# Minimal context layer (AGENTS.md + docs)
curl -sSL https://github.com/rafex/SpecNative-Development/releases/latest/download/install.py \
  | python3 - --target /path/to/your/repo --profile context

# Full spec lifecycle + CI/CD pipelines (recommended)
curl -sSL https://github.com/rafex/SpecNative-Development/releases/latest/download/install.py \
  | python3 - --target /path/to/your/repo --profile team

# Full setup with examples
curl -sSL https://github.com/rafex/SpecNative-Development/releases/latest/download/install.py \
  | python3 - --target /path/to/your/repo --profile platform --include-examples
```

Or download once and run locally:

```bash
python3 install.py --target /path/to/your/repo --profile team
python3 install.py --target /path/to/your/repo --profile platform --include-examples
```

### Install or repair the global MCP

Install the MCP once per user and machine. It discovers the SpecNative
repository from the workspace; repositories never contain the MCP runtime.

```bash
curl -sSL https://github.com/rafex/SpecNative-Development/releases/latest/download/install.py \
  | python3 - --global
```

Or locally:

```bash
python3 install.py --global
```

### Installation profiles

Profiles are cumulative — each one adds files on top of the previous layer.

| Profile | What it installs | Best for |
|---------|-----------------|----------|
| `context` | Core context plus navigation indexes, `SESSION.md` and `.specnative/{README,MCP,SCHEMA}.md`; no task templates or examples | Solo devs and projects that want a coherent AI context layer |
| `spec` | **context** + task template and complete planning/review workflows | Startups and solo devs building spec-first without CI/CD |
| `team` *(default)* | **spec** + `spec-native/pipelines/{CI,CD}.md` · `.specnative/{CLI,SCHEMA}.md` | Teams with automated pipelines and pull request workflows |
| `platform` | **team** + `README.md` (if absent) + authentication example initiative | Open-source projects and orgs that need reference implementations |

Add `--include-examples` to any profile to include the example authentication initiative.

Use `--migrate-local --target /path/to/repo` after `--global` to remove
recognised legacy local runtime files without touching unrelated configuration.

Run `python3 install.py --doctor` to verify the user-scoped runtime and its
Codex, OpenCode, Claude Desktop and Claude Code registrations (exit code 1 on failure).

---

## Repository layout

```
AGENTS.md                    # Meta-index — what is SpecNative, where is everything, MCP reference
spec-native/
├── README.md                # Navigation index
├── PRODUCT.md               # Problem, users, goals (permanent)
├── ARCHITECTURE.md          # System structure and boundaries
├── STACK.md                 # Tech stack and version constraints
├── CONVENTIONS.md           # Code rules, naming, testing
├── COMMANDS.md              # Project-specific dev/test/build commands
├── DECISIONS.md             # Persistent decisions and trade-offs
├── ROADMAP.md               # Temporal direction
├── TRACEABILITY.md          # Cross-artifact links
├── SESSION.md               # Active work state — for multi-agent continuity
├── specs/
│   └── <initiative>/SPEC.md
├── tasks/
│   └── <initiative>/TASKS.md
├── backlog/                 # Generated delivery-board views; never edit state here
├── workflows/               # PLANNING.md, IMPLEMENTATION.md, REVIEW.md
└── pipelines/               # CI.md, CD.md — CI/CD context
.specnative/                 # Framework infrastructure
├── SCHEMA.md                # Framework contract (required files, states)
├── CLI.md                   # CLI reference
├── MCP.md                   # MCP server configuration per agent
└── specnative_mcp.py        # MCP server (installed automatically)
```

### Document ownership — one truth per document

| Document | Owns |
|---|---|
| `spec-native/PRODUCT.md` | Problem, users, goals, non-goals |
| `spec-native/specs/*/SPEC.md` | What must be built in this initiative (time-bounded) |
| `spec-native/DECISIONS.md` | Persistent trade-offs future initiatives must respect |
| `spec-native/ROADMAP.md` | Temporal direction without implementation detail |
| `spec-native/ARCHITECTURE.md` | System structure, modules, boundaries |
| `spec-native/CONVENTIONS.md` | Naming, style, testing, commit conventions |
| `spec-native/COMMANDS.md` | Project commands only — never framework CLI |
| `spec-native/tasks/**/TASKS.md` | Executable plan with state, owner, close criteria |
| `spec-native/TRACEABILITY.md` | Cross-artifact links (update at initiative close) |
| `spec-native/pipelines/CI.md` | Automated gate definitions |
| `spec-native/pipelines/CD.md` | Delivery process and environments |
| `spec-native/SESSION.md` | Active work state for multi-agent continuity |

---

## Framework tooling

### CLI — `tools/specnative.py`

```bash
python3 tools/specnative.py status --target /path/to/project              # Spec and task state overview
python3 tools/specnative.py validate --target /path/to/project            # Check required files and TOML
python3 tools/specnative.py export-index --target /path/to/project        # Export specs/tasks as JSON
python3 tools/specnative.py export-traceability --target /path/to/project # Export traceability matrix as JSON
python3 tools/specnative.py board --target /path/to/project               # Derived delivery board
python3 tools/specnative.py board --target /path/to/project --format mermaid
python3 tools/specnative.py github-project plan --target /path/to/project # No-side-effect export plan
```

### Quality tools

```bash
python3 tools/measure_context.py --repo /path/to/project    # tokens an agent pays at session start
python3 tools/check_duplication.py tools install.py         # fail on duplicated functions (CONV-0001)
```

`measure_context.py` starts the MCP server and reports the schema, `AGENTS.md`
and `context_snapshot` cost (tokens estimated as characters / 4). It needs the
`mcp` package. `check_duplication.py` compares functions by syntax tree, so a
renamed copy is found too; declare an intentional copy with
`# dup-ok: <reason>`. It is published as a release asset so other repositories
can fetch it instead of copying it.

### Work management

`TASKS.md` remains the only editable execution record. `board` calculates
`ready`, `in_progress`, `blocked`, `waiting`, and `done` from task state and
dependencies; it is not a second backlog file. A task can reach `done` only
when it records completion evidence in addition to planned validation.

GitHub Projects is optional and currently begins with a deterministic export
plan. Copy `.specnative/integrations/github-project.toml.example`, configure
the ProjectV2 node ID and status names, then inspect the JSON produced by
`github-project plan`. It performs no network requests and does not make
GitHub authoritative.

### MCP server — `tools/specnative_mcp.py` (v0.10) <!-- MCP_VERSION -->

Exposes the repository as MCP resources, tools, and prompts so any MCP-compatible
agent works spec-first without manually navigating the file tree.

**v0.5 adds multi-agent continuity** — agents can checkpoint their work and resume
from exactly where another agent left off, regardless of which agent or tool was used.

**Resources** — context documents by URI:

```
spec://agents                  → AGENTS.md
spec://session                 → spec-native/SESSION.md  ← NEW
spec://context/product         → spec-native/PRODUCT.md
spec://context/architecture    → spec-native/ARCHITECTURE.md
spec://context/decisions       → spec-native/DECISIONS.md
spec://context/roadmap         → spec-native/ROADMAP.md
spec://pipelines/ci            → spec-native/pipelines/CI.md
spec://schema                  → .specnative/SCHEMA.md
```

**Tools**:

| Tool | Description |
|------|-------------|
| `status()` | Spec and task state overview |
| `validate()` | Check required files |
| `list_specs()` | List specs with states |
| `list_tasks(initiative)` | List tasks for an initiative |
| `board(format?)` | Read-only delivery board derived from canonical task files |
| `capture_backlog_item(...)` | Capture an executable task or a triaged intake idea |
| `list_decisions(tag?)` | List persistent decisions by tag |
| `list_architecture(tag?)` | List architecture artifacts by tag |
| `list_conventions(tag?)` | List convention artifacts by tag |
| `read_context_artifact(id)` | Read one decision, architecture, or convention artifact |
| `read_spec(initiative)` | Read a spec file |
| `read_context(document)` | Read a context document |
| `export_index(detailed=False)` | Export specs/tasks as JSON; `detailed=True` adds each task and decision |
| `brief()` | Level 0 orientation (~300 tokens): project, session, board and what to load next |
| `context_snapshot(initiative?, budget_tokens?, full?)` | Level 1 compact context that fits a token budget (default 4000); `full=True` returns the legacy unbounded dump |
| `resume()` | Read SESSION.md and return continuity summary |
| `checkpoint(initiative, task_id, intent, next_steps, ...)` | Save work state |
| `update_task(initiative, task_id, state, notes?, completion_evidence?)` | Update task state; evidence is required to close |
| `log_decision(title, context, decision, consequences)` | Append decision |
| `log_architecture(title, context, design, consequences)` | Create an architecture artifact and refresh its index |
| `log_convention(title, rationale, rule, consequences)` | Create a convention artifact and refresh its index |

**Opt-in write tools** (`--enable-write-tools` or `SPECNATIVE_ENABLE_WRITE_TOOLS=1`): `write_spec` and `write_tasks` replace whole documents after an explicit approval, so they are not registered by default.

**Profiles**: `--profile basic` (or `SPECNATIVE_PROFILE=basic`) registers only the 12 tools and 3 prompts the template's `AGENTS.md` tells an agent to use, cutting the schema from about 7,150 to about 3,100 tokens. `full` is the default.

**Prompts**: `start_initiative`, `plan_tasks`, `implement_task`, `review_against_spec`, `handoff`, `record_decision`, `record_architecture`, `record_convention`, `close_initiative`

#### Global configuration

`python3 install.py --global` installs one runtime in the user data directory
and registers it in the user configuration for Codex, OpenCode, and Claude
Code when available. No project `opencode.json` or `.codex/config.toml` is
created. The server discovers `AGENTS.md` and `spec-native/` from the active
workspace; `SPECNATIVE_REPO` or `select_repository(path)` are fallbacks.

The runtime lives in `~/Library/Application Support/SpecNative` (macOS),
`$XDG_DATA_HOME/specnative` (Linux) or `%LOCALAPPDATA%\SpecNative` (Windows), so
no `sudo` is needed. Re-running `--global` updates it idempotently, and
`python3 install.py --doctor` checks the runtime and every client registration.
Claude Desktop is configured only when it is installed.

---

## Core principles

- **Specification-first.** Behavior is defined before implementation. Specs are executable context, not documentation afterthoughts.
- **Repository as context system.** Durable project knowledge lives in files, not transient chat history.
- **One truth per document.** Facts exist in one authoritative document. Never duplicated across prompts, tickets, or local notes.
- **Deterministic navigation.** Agents read `AGENTS.md` first, navigate via `README.md` files, load minimum context for the task.
- **TOML is optional.** Documents are valid without TOML metadata. Add it when you want `validate`/`status`/`export` CLI commands to work automatically.
- **Minimal runtime dependency.** No specific agent runtime or proprietary orchestration required.

---

## How agents work with a SpecNative repository

**Any agent, any tool** — Claude Code, Codex, Cursor, or any other — follows the same flow:

1. Read `AGENTS.md` — what is SpecNative, where is everything, how to use MCP.
2. Call `resume()` — check if another agent left work in progress.
3. Call `brief()`, then `context_snapshot(initiative)` (compact, budgeted) or read `spec-native/ROADMAP.md` for orientation.
4. Read `spec-native/DECISIONS.md` — respect persistent trade-offs.
5. Review or create a spec in `spec-native/specs/`.
6. Derive tasks in `spec-native/tasks/`.
7. Implement following `spec-native/workflows/IMPLEMENTATION.md`.
8. Record decisions with `log_decision()` as they emerge.
9. Call `checkpoint()` before ending the session.
10. Update `spec-native/TRACEABILITY.md` when the initiative closes.

**With the MCP server**, agents access all of this through typed resources and structured prompts. No manual file navigation. No context lost between sessions.

### Multi-agent continuity

```
Agent A (Claude Code) — runs out of tokens mid-task:
  → checkpoint(initiative='auth', task_id='TASK-AUTH-0002',
               intent='Implementing JWT middleware',
               next_steps='1. Add /refresh endpoint\n2. Write integration tests',
               context_notes='JWT secret in env AUTH_SECRET. Do not hardcode.')

Agent B (Codex) — picks up the work:
  → resume()
  ← "Task TASK-AUTH-0002 in progress. Next: Add /refresh endpoint..."
  → Continues without friction, no context lost
```

SESSION.md is versioned in git — any agent on any machine can resume.

---

## When to use this

Most useful when:
- AI-assisted coding is a regular part of the workflow.
- Repeated context explanation across sessions is costly.
- Multiple agents or contributors need to work from the same architectural assumptions.
- Deterministic and auditable workflows matter.

Less useful for very small, short-lived prototypes where maintaining structured context exceeds the value of reuse.

---

## Versions

| Version | Highlights |
|---|---|
| v0.1 | Initial concept — context documents in `agents/` |
| v0.2 | Structured specs and task files |
| v0.3 | Framework contract (`.specnative/`), `pipelines/`, `install.py`, TOML optional, `status` command |
| v0.4 | MCP server — resources, tools, and prompts for Claude Code, Claude Desktop, OpenCode, Codex |
| v0.4.7–v0.4.9 | `--reinstall` flag · Auto-generate `opencode.json` · Profile documentation improved |
| v0.5.0 | `agents/` → `spec-native/` · tasks/workflows/pipelines consolidated · `SESSION.md` · Multi-agent continuity tools |
| v0.6.0 | Native agent commands (`/spec-init`, `/spec-update`, `/spec-status`, `/spec-handoff`) · `codex.toml` · `opencode.json` prompts · `specnative init/update` CLI |
| v0.6.1 | `read_template()` · `update_section()` — safe incremental doc updates, Copilot compatible |
| v0.6.2 | Fix `opencode.json` schema compliance (`command` key, `instructions` for AGENTS.md auto-load) |
| **v0.7.0** | **Archetypes (`java-hexagonal` built-in) · Spec templates · Decision snippets · `.specnative/archetypes/` + `.specnative/templates/`** |
| **v0.8.0** | **Short `/spec` workflow · Skills · Markdown backlog · Context indexes · GitHub Projects export plan** |
<!-- END_VERSIONS -->

---

## License

License information will be added by the project maintainers.
