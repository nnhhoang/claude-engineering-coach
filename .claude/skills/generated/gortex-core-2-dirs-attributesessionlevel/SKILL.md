---
name: gortex-core-2-dirs-attributesessionlevel
description: "Work in the core +2 dirs · attributeSessionLevel area — 86 symbols across 6 files (52% cohesion)"
---

# core +2 dirs · attributeSessionLevel

86 symbols | 6 files | 52% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-consumption.ts`
- `core/analyzer-insights.ts`
- `core/analyzer-workflows.ts`
- `core/dsl/interpreter.ts`
- `core/metric-engine.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | has |
| `core/analyzer-consumption.ts` | session, output, totalInput, fallback, monthMap, ... |
| `core/analyzer-insights.ts` | request, session, ts, sessions, hour, ... |
| `core/analyzer-workflows.ts` | normalized, tokenize, stop |
| `core/dsl/interpreter.ts` | weeksSinceNew, seen, reqs, isNew, b, ... |
| `core/metric-engine.ts` | allIds, resolveDependencies, visit, missing, id, ... |

## Entry Points

- `core/dsl/interpreter.ts::computeLangExploration`

## Connected Communities

- **core +5 dirs** (13 cross-edges)
- **core +3 dirs · push** (4 cross-edges)
- **core +1 dirs · add** (4 cross-edges)
- **core +3 dirs · trim** (3 cross-edges)
- **core +2 dirs · getAiCredits** (2 cross-edges)
- **core +2 dirs · getAiCreditBurndown** (2 cross-edges)
- **dsl +1 dirs · toNum** (2 cross-edges)
- **core +2 dirs · reduce** (1 cross-edges)
- **core · resolveTokens** (1 cross-edges)
- **core +3 dirs · parseAllLogsAsyncDetailed** (1 cross-edges)
- **core +2 dirs · isArray** (1 cross-edges)
- **core +3 dirs · getSessions** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-56"
smart_context with task: "understand core +2 dirs · attributeSessionLevel", format: "gcx"
find_usages with id: "core/dsl/interpreter.ts::computeLangExploration", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
