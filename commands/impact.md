---
description: Symbol-level impact analysis — call chains, blast radius, dataflow (powered by gortex)
argument-hint: "[symbol or file, default: symbols touched by the current diff]"
---

Symbol-level impact analysis for `$ARGUMENTS` via the gortex code-intelligence engine.

1. Check what is available, in order: gortex MCP tools connected in this session (`gortex init` registers them machine-wide), else the `gortex` CLI. If neither, present these as friendly setup steps and STOP — not an error: `curl -fsSL https://get.gortex.dev | sh`, then `gortex track <this repo>` once, and `gortex init` for one-time agent configuration.
2. Resolve the target: the symbol or file named in the arguments; with no arguments, the symbols touched by the current uncommitted diff.
3. Query the graph for the target: incoming and outgoing call chains, blast radius, and dataflow — through the MCP tools when connected, otherwise the CLI equivalents.
4. Present only the slice that changes decisions: direct callers and callees, the transitive blast radius with its depth, and any cross-repo contract hits. Skip unaffected neighbors.
5. Close with one line: `/coach:review` runs the diff-level risk-scored review when the change is ready to ship.
