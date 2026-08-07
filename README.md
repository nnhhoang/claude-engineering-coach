# claude-engineering-coach

**A native Claude Code plugin** that coaches you on your AI-assisted coding —
without leaving the Claude Code terminal. Get usage summaries, anti-pattern
coaching, tool comparisons, and flow analysis via MCP tools and `/coach:*`
slash commands. (It can still read Codex / OpenCode / Copilot sessions too, but it
**runs inside Claude Code**.)

Local-only · read-only · zero telemetry.

> Reuses the analytics core of Microsoft's
> [AI Engineering Coach](https://github.com/microsoft/ai-engineering-coach) — but that
> is a **VS Code / GitHub Copilot** extension. **This one is built for Claude Code:** it
> ships as a Claude Code plugin, so the coaching lives where you already work.
> MIT-licensed. **Not affiliated with, sponsored by, or endorsed by Microsoft.** See `NOTICE`.

---

## What it does

Two sides of one product: **how you work** and **what your harness is made of**.

### Coaching — how you work

It reads your on-disk AI session logs (e.g. `~/.claude/projects/**/*.jsonl`) and
turns them into actionable coaching:

- **`/coach:summary`** — sessions, output, and your top anti-patterns
- **`/coach:improve`** — prioritized, evidence-backed recommendations
- **`/coach:compare`** — your AI tools side-by-side (sessions, LOC, models, cancel rates)
- **`/coach:flow`** — deep-work scores, best hours, session continuity

### Harness map — what your setup is made of

Powered by [skill-map](https://github.com/crystian/skill-map) (MIT), integrated
through its CLI. Coach joins skill-map's **config graph** (every skill, command,
and agent file with its token weight and issues) with its own **transcript
analytics** (what you actually invoke) — answering what neither can alone:

- **`/coach:map`** — one dashboard: a graded 0–100 **harness health score**,
  **skill ROI** (which skills earn their context-window cost, which are dormant
  **dead weight** — with the token count deleting them reclaims), **unmapped
  usage** (sessions invoking skills the map no longer has), and skill-map's
  deterministic issues (trigger collisions, broken references, reserved names).

MCP tools behind it: `coach_map`, `coach_mapIssues`, `coach_skillRoi`,
`coach_harnessHealth`. The map features light up when the `sm` CLI is present
(`npm i -g @skill-map/cli`, then `sm init` once per project); without it, every
map tool answers with setup guidance instead of an error, and all coaching
features work regardless.

Claude can also call the underlying tools on its own — just ask *"how was my
coding this week, and what should I improve?"* or *"which of my skills are dead
weight?"*

Nothing leaves your machine: the server parses your logs in-process, redacts
secrets before any output reaches the model, and never writes to your session
files. The map side only reads skill-map's persisted scan (a rescan runs only
when you explicitly ask for `refresh`).

---

## Integrations

Each integration follows the same rule as the map features: if the tool is
installed it lights up, and if it is not, the command answers with setup
guidance instead of an error. Coaching always works regardless.

### Memory — [agentmemory](https://github.com/rohitg00/agentmemory) (Apache-2.0)

Persistent cross-session memory: what past sessions learned, searchable by
hybrid semantic + keyword + knowledge-graph retrieval, so context survives
`/clear` and new sessions.

- `.mcp.json` registers the `agentmemory` MCP server (`npx -y @agentmemory/mcp`).
  It connects when the local agentmemory service is running (`npm i -g
  @agentmemory/agentmemory`, then `agentmemory`); without it the server simply
  shows disconnected and nothing else is affected.
- **`/coach:remember`** — `save <insight>` persists a decision with project
  context; anything else is a recall query (`memory_smart_search`). The live
  viewer runs at `localhost:3113`.

### Review — [code-review-graph](https://github.com/PackMaaan/code-review-graph) (MIT)

A Tree-sitter structural map of the repo with risk-scored blast-radius
analysis (fork of
[tirth8205/code-review-graph](https://github.com/tirth8205/code-review-graph)),
so review reads the affected slice instead of the whole codebase.

- **`/coach:review`** — incrementally updates the graph, gets
  `detect-changes --brief` for the current diff, and reviews only the impacted
  files, callers, and covering tests.
- Setup: `pip install code-review-graph`, then `code-review-graph build` once
  per repo. Optionally `code-review-graph install --platform claude-code`
  registers its MCP server (impact radius, review context, graph queries).

### Impact — [gortex](https://github.com/zzet/gortex) (Apache-2.0)

A local code-intelligence engine (single Go binary, 250+ tree-sitter grammars,
zero external dependencies) that indexes repos into a knowledge graph:
symbol-level call chains, blast radius, and dataflow at a fraction of the
tokens of raw file reads.

- **`/coach:impact`** — call chains, blast radius, and dataflow for a symbol
  or file (default: the current diff), via gortex's MCP tools when connected
  or the CLI otherwise.
- Setup: `curl -fsSL https://get.gortex.dev | sh`, `gortex track <repo>`,
  then `gortex init` once — it configures MCP for every agent it detects on
  the machine.

### Token filtering — [rtk](https://github.com/PackMaaan/rtk) (Apache-2.0)

Rust Token Killer (fork of [rtk-ai/rtk](https://github.com/rtk-ai/rtk)): a CLI
proxy that filters noisy Bash output (git, npm, cargo, pytest, docker, ...)
before it reaches the model's context window — typically 60–90% fewer tokens
per command.

- The plugin ships a `PreToolUse` hook (`hooks/hooks.json`) that pipes Bash
  commands through `rtk hook claude` **when `rtk` is installed** and passes
  them through untouched otherwise.
- Already ran `rtk init -g`? The global hook stays authoritative — rtk skips
  commands that are already rewritten, so the plugin hook is a harmless no-op.
- Setup: `brew install rtk` (or the install script), then `rtk gain` any time
  to see the tokens it saved you.

### Diagrams — [architecture-diagram-creator](https://github.com/mhattingpete/claude-skills-marketplace) (Apache-2.0)

A vendored skill (see `VENDOR.md` for the upstream pin) that generates a
self-contained HTML architecture page — business context, SVG data-flow and
pipeline diagrams, system layers, features, deployment — written to
`[project]-architecture.html`.

- No setup: it ships with the plugin under `skills/`. Ask for "an architecture
  diagram of this project" and the skill takes over.

### Prompt optimization — [GEPA](https://gepa-ai.github.io/gepa/) (Apache-2.0)

A **dev-time** tool (`optimizer/`) that evolves this plugin's own command
prompts against a scored task suite, using GEPA's reflective evolution: the
evaluator returns *why* an answer was wrong, and a reflection model rewrites
the instruction to fix it.

It is not part of the plugin runtime — the MCP server never imports it and it
cannot run in your session. It proposes edits to two Markdown files; you read
the diff and apply them:

```bash
npm run optimizer:setup      # venv + pinned gepa==0.1.4
npm run optimizer:estimate   # worst-case spend, calls no model
npm run optimizer:dry-run    # whole pipeline offline, $0
./scripts/optimizer.sh optimize --max-metric-calls 40 --max-cost 2
./scripts/optimizer.sh diff && ./scripts/optimizer.sh apply --yes
```

`optimize` writes only into `optimizer/runs/<id>/`; `apply` is a separate
command gated on an explicit allowlist, a clean git tree, unchanged content
hashes, and `--yes`, with a backup and `rollback`. Codebase retrieval degrades
through gortex → code-review-graph → ripgrep → git grep rather than binding to
the IDE's private `@codebase` index. VS Code tasks and debugger configs are in
`.vscode/`.

Full rationale, the risk register, and what each control is tested by:
[`optimizer/README.md`](optimizer/README.md).

---

## Install

Requires **Node ≥ 18** (the bundled MCP server runs with `node`). No `npm install`
needed — the server bundle and rule assets are committed.

### Easiest — install straight from GitHub (no local path)

In an interactive Claude Code session:

```text
/plugin marketplace add nnhhoang/claude-engineering-coach
/plugin install coach@devempower-coach
/reload-plugins
```

Here `marketplace add` points at the **GitHub repo** (`owner/repo`), so there is
no folder path to fill in. The marketplace name `devempower-coach` is read from
`.claude-plugin/marketplace.json`; you use it in the `install coach@devempower-coach`
step. Choose a scope when prompted (Local is fine for yourself).

### Local dev — clone and load directly

```bash
git clone https://github.com/nnhhoang/claude-engineering-coach.git
cd claude-engineering-coach
claude --plugin-dir .
```

The `.` means "this folder" — nothing to fill in. Loads the plugin (commands +
MCP server) for that session only.

> Note: an earlier draft showed `/plugin marketplace add /path/to/claude-engineering-coach`.
> That `/path/to/...` was just a **placeholder** for "wherever you cloned it" — the
> two methods above avoid it entirely (one uses `owner/repo`, the other uses `.`).

### Verify

```text
/mcp
```

You should see the **`coach`** server connected with **18 tools**. Then run:

```text
/coach:summary
```

---

## MCP tools (18)

**Session analytics** — `coach_summary`, `coach_activity`, `coach_credits`,
`coach_codeProduction`, `coach_flow`, `coach_patterns`, `coach_insights`,
`coach_wellbeing`, `coach_workflows`, `coach_harnessComparison`,
`coach_sessions`, `coach_contextHealth`.

**Harness map** (skill-map) — `coach_map`, `coach_mapIssues`, `coach_skillRoi`,
`coach_harnessHealth`.

**Security** — `coach_trust` (the rule trust-gate consent surface: status /
approve-by-sha256 / revoke).

**Lifecycle** — `coach_reload` (re-read logs after new sessions).

When no date range is given, tools default to the **last 90 days**. Pass
`fromDate` / `toDate` (ISO `YYYY-MM-DD`) to widen or narrow.

---

## How it works

```
core/                vendored analytics (parsers, analyzers, 45 rule + 10 metric .md)
  ├─ formatters.ts   pure formatter functions
  ├─ redact-secrets.ts  hardened redaction — the last boundary before the model
  └─ rule-trust.ts   trust-on-first-use for rule packs
mcp/
  ├─ tool-defs.ts    17 tools (+ 90-day default + secret redaction)
  ├─ analyzer-cache.ts  lazy, cached Analyzer over parseAllLogs(findLogsDirs())
  ├─ trust.ts        fail-closed rule trust gate (coach_trust is its surface)
  ├─ server.ts       MCP stdio server (list / call / reload) — +coach_reload = 18
  └─ dist/server.mjs committed esbuild bundle (+ rules/ + metrics/ assets)
commands/            8 commands: summary · improve · compare · flow · map ·
                     remember · review · impact
hooks/hooks.json     PreToolUse hook piping Bash through rtk when installed
skills/              vendored skills (architecture-diagram-creator)
optimizer/           GEPA prompt optimizer (dev-time only, never loaded at runtime)
.claude-plugin/      plugin.json + marketplace.json
.mcp.json            registers the bundled "coach" server + agentmemory
```

The analytics engine is reused verbatim from upstream (it was already VS Code-free).
Only the integration layer (`mcp/`) and packaging are new.

A rendered system overview — data flow, processing pipeline, layered
architecture, deployment — lives in
[`docs/claude-engineering-coach-architecture.html`](docs/claude-engineering-coach-architecture.html)
(open it in a browser).

### Rebuild after changing `mcp/**` or re-vendoring `core/`

```bash
npm install   # first time only
npm run build # → mcp/dist/server.mjs (+ copies rule/metric assets)
npm test      # core-smoke, tool-defs, analyzer-cache, server.e2e
```

The build commits its output (`mcp/dist/`) so the plugin runs on a fresh clone
with only `node`.

---

## Attribution & license

This project vendors the analytics core of
[microsoft/ai-engineering-coach](https://github.com/microsoft/ai-engineering-coach)
(MIT). Vendored files under `core/` keep their original Microsoft copyright
headers; see `NOTICE` and `VENDOR.md` for the exact upstream commit.

Licensed under the [MIT License](LICENSE). Not affiliated with Microsoft.
