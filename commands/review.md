---
description: Blast-radius code review of the current changes (powered by code-review-graph)
argument-hint: "[base ref to diff against, default: working tree vs HEAD]"
---

Review the current changes by blast radius, not by reading the whole repo.

1. Check the CLI is present (`code-review-graph --version`). If it is not, present these as friendly setup steps and STOP — not an error: `pip install code-review-graph`, then `code-review-graph build` once in the repo (optionally `code-review-graph install --platform claude-code` to add its MCP server with the full graph toolset).
2. If the repo has no graph yet, run `code-review-graph build` (first build parses the codebase; later runs are incremental and take seconds).
3. Run `code-review-graph update --brief`, then `code-review-graph detect-changes --brief` against `$ARGUMENTS` (default: uncommitted changes vs HEAD). This yields the risk-scored impact: affected files, functions, and the tests that cover them.
4. Review ONLY that slice — the changed files plus the impacted callers and tests the graph named. For each risk-scored item check the classic failure modes: a contract changed without its callers, a branch whose covering test no longer reaches it, references to symbols that moved.
5. Present a short verdict per changed file, the impact radius (what else could break and why), and the specific tests to run before merging. Lead with the highest-risk item.
