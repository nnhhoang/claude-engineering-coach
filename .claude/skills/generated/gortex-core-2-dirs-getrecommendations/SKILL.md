---
name: gortex-core-2-dirs-getrecommendations
description: "Work in the core +2 dirs · getRecommendations area — 73 symbols across 4 files (71% cohesion)"
---

# core +2 dirs · getRecommendations

73 symbols | 4 files | 71% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-patterns.ts`
- `core/analyzer.ts`
- `core/types/analytics-types.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | toFixed |
| `core/analyzer-patterns.ts` | r, PatternsAnalyzer, ratio, withRefs, checkModelTaskAlignment, ... |
| `core/analyzer.ts` | f, getRecommendations |
| `core/types/analytics-types.ts` | RecommendationResult |

## Connected Communities

- **core +5 dirs** (16 cross-edges)
- **core +2 dirs · reduce** (4 cross-edges)
- **core +3 dirs · trim** (3 cross-edges)
- **core +1 dirs · add** (2 cross-edges)
- **core +2 dirs · toDateStr** (1 cross-edges)
- **core +2 dirs · includes** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-14"
smart_context with task: "understand core +2 dirs · getRecommendations", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
