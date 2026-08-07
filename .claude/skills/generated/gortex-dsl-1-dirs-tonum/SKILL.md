---
name: gortex-dsl-1-dirs-tonum
description: "Work in the dsl +1 dirs · toNum area — 126 symbols across 3 files (77% cohesion)"
---

# dsl +1 dirs · toNum

126 symbols | 3 files | 77% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/dsl/interpreter.ts`
- `core/dsl/safe-regex.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | toUpperCase |
| `core/dsl/interpreter.ts` | count, ws, sessions, computeYoloStats, pf, ... |
| `core/dsl/safe-regex.ts` | s, input, re, testSafe |

## Entry Points

- `core/dsl/interpreter.ts::checkElem`
- `core/dsl/interpreter.ts::evaluatePipe`
- `core/dsl/interpreter.ts::computeFlowScoreStats`

## Connected Communities

- **core +5 dirs** (10 cross-edges)
- **core +3 dirs · trim** (9 cross-edges)
- **core +2 dirs · isArray** (8 cross-edges)
- **dsl · evaluate** (6 cross-edges)
- **core +3 dirs · getSessions** (3 cross-edges)
- **core +2 dirs · reduce** (3 cross-edges)
- **core +2 dirs · attributeSessionLevel** (3 cross-edges)
- **core +3 dirs · push** (3 cross-edges)
- **core +2 dirs · getRecommendations** (2 cross-edges)
- **core +2 dirs · includes** (1 cross-edges)
- **core +2 dirs · warnCore** (1 cross-edges)
- **dsl · groupTopBySum** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-37"
smart_context with task: "understand dsl +1 dirs · toNum", format: "gcx"
find_usages with id: "core/dsl/interpreter.ts::checkElem", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
