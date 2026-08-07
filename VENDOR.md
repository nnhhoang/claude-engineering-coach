# Vendored code

`core/` is copied from the upstream project:

- Source: https://github.com/microsoft/ai-engineering-coach
- Upstream commit: `c2eb1e519461f7ddad85155a395e756460b9f9ce`
- Vendored on: 2026-08-03
- What: all of `src/core/**` (excluding `rule-compiler.ts`, `*.test.ts`, `*.bench.ts`)
  plus `src/mcp/formatters.ts` (moved to `core/formatters.ts`, imports patched).

To re-sync, run `scripts/sync-upstream.sh [ref]` (default `upstream/main`). It
re-copies the vendored subset, re-applies `patches/*.patch`, bumps the pin
above, rebuilds the bundle, and runs the full test suite. The
`sync-upstream` GitHub Actions workflow runs the same script weekly and opens
a PR when upstream has moved. Verified round-trip: syncing at the pinned
commit reproduces the tree byte-identically.

## Local patches (must be re-applied after any re-sync)

1. **`core/formatters.ts`** — import paths rewritten for the vendored layout.
2. **`core/redact-secrets.ts`** — hardened beyond upstream. Upstream anchors its
   two assignment patterns with `\b`, which cannot match between `_` and a
   letter (`_` is a word character), so every `AWS_SECRET_ACCESS_KEY=…` /
   `DATABASE_PASSWORD=…` assignment escaped redaction. Replaced with an explicit
   `(?<![A-Za-z0-9])` lookbehind plus a credential-shaped-identifier pattern,
   added ~12 provider token formats, SSN and Luhn-checked card numbers, and a
   placeholder denylist. Provider-prefix minimum lengths are deliberately below
   the real token lengths: formatters slice transcripts to 120/200-char previews
   BEFORE redaction, and a mid-token cut (`ghp_016C7e2f`) must still be masked.
   Regression corpus lives in `test/redact-secrets.test.ts` — run it after
   re-syncing to confirm the patch survived.
3. **`core/rule-trust.ts`** — `Thenable<void>` (a vscode-extension-host global
   that does not exist in this headless port) replaced with `PromiseLike<void>`,
   which is what vscode's alias resolves to. Fixes a standing tsc error.
   (`patches/0003`)
4. **`core/dsl/safe-regex.ts`** — `tokensOverlap` rewritten to not rely on
   discriminant narrowing: this build uses `strict: false`, where the null
   guard never removes `null` from the `FirstToken` union and narrowing on
   `.set` silently bails (5 standing tsc errors). Explicit `Extract<>` casts,
   behavior identical. (`patches/0004`)
5. **`core/detector-registry.ts`** — per-rule error containment. Upstream runs
   `resolveInheritance` / `parsePipeline` / `executePipeline` unguarded, so one
   rule whose DSL throws (e.g. a parse error in its match expression) sinks
   every detector and turns ALL analysis tools into errors. Wrapped both the
   registry build and the per-rule `run` in try/catch: a failing rule is
   skipped with a `warnCore` message. Pinned by
   `test/dsl-sandbox.test.ts` ("no denial-of-analysis").

## Other vendored assets

### `skills/architecture-diagram-creator/`

- Source: https://github.com/mhattingpete/claude-skills-marketplace
  (path `visual-documentation-plugin/skills/architecture-diagram-creator/`)
- Upstream commit: `71429f72e5c298a354e71cfe1d3cb2722b20d4f9`
- Vendored on: 2026-08-05
- License: Apache-2.0 (see NOTICE)
- What: `SKILL.md`, `assets/templates/*.html`, `references/example_architecture.html`,
  copied verbatim — no local patches. To re-sync, re-copy the directory at a
  newer upstream commit and bump the pin above.

## MCP-side security wiring (not vendored — lives in `mcp/`)

The vendored trust-on-first-use module (`core/rule-trust.ts`) is inert without
a gate installed. `mcp/trust.ts` + `mcp/trust-init.ts` install a fail-closed
gate at server startup (file-backed approvals in
`~/.ai-engineer-coach/trust.json`), and the `coach_trust` tool in
`mcp/tool-defs.ts` is the consent surface (status / approve-by-sha256 /
revoke). `trust-init` must stay the FIRST import in `mcp/server.ts` — see the
comment there. End-to-end coverage: `test/security.e2e.test.ts`.
