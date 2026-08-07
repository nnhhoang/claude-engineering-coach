---
name: gortex-core-1-dirs-add
description: "Work in the core +1 dirs · add area — 78 symbols across 6 files (66% cohesion)"
---

# core +1 dirs · add

78 symbols | 6 files | 66% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-consumption.ts`
- `core/analyzer-insights.ts`
- `core/analyzer-patterns.ts`
- `core/parser-vscode-cli.ts`
- `core/parser.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | add |
| `core/analyzer-consumption.ts` | totalOutputTokens, harnessMap, sessionMap, harness, harnessMap, ... |
| `core/analyzer-insights.ts` | reqs, ts, request, session, getUsedMigrationFeatures, ... |
| `core/analyzer-patterns.ts` | r, count, features, checkFeatureBreadth, score, ... |
| `core/parser-vscode-cli.ts` | turn, ts, code, handleToolExecutionStart, toolName, ... |
| `core/parser.ts` | updateRunningStats, f, block, si, req |

## Entry Points

- `core/parser-vscode-cli.ts::handleToolExecutionStart`

## Connected Communities

- **core +2 dirs · attributeSessionLevel** (5 cross-edges)
- **core +5 dirs** (5 cross-edges)
- **core +2 dirs · isArray** (3 cross-edges)
- **core +3 dirs · trim** (3 cross-edges)
- **core +2 dirs · includes** (2 cross-edges)
- **core +2 dirs · toDateStr** (1 cross-edges)
- **core +2 dirs · getRecommendations** (1 cross-edges)
- **core +1 dirs · str** (1 cross-edges)
- **core +2 dirs · reduce** (1 cross-edges)
- **core +3 dirs · push** (1 cross-edges)
- **core +1 dirs · addModelUsage** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-12"
smart_context with task: "understand core +1 dirs · add", format: "gcx"
find_usages with id: "core/parser-vscode-cli.ts::handleToolExecutionStart", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
