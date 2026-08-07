---
name: gortex-core-2-dirs-getaicredits
description: "Work in the core +2 dirs · getAiCredits area — 130 symbols across 7 files (67% cohesion)"
---

# core +2 dirs · getAiCredits

130 symbols | 7 files | 67% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-base.ts`
- `core/analyzer-consumption.ts`
- `core/analyzer.ts`
- `core/helpers.ts`
- `core/rule-pipeline.ts`
- `core/types/analytics-types.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | keys |
| `core/analyzer-base.ts` | keys, sorted, f, anchorFromDate |
| `core/analyzer-consumption.ts` | getAiCredits, r, harnessMap, f, reqs, ... |
| `core/analyzer.ts` | getTokenCoverage, f, getAiCredits, f |
| `core/helpers.ts` | sorted, start, result, days, fillDayRange, ... |
| `core/rule-pipeline.ts` | ctx, rule, buildRuleContext |
| `core/types/analytics-types.ts` | TokenCoverageHarness, AiCreditModelBreakdown, TokenCoverageTimeline, TokenCoverageTimelineCell, AiCreditData, ... |

## Connected Communities

- **core +5 dirs** (30 cross-edges)
- **core +2 dirs · reduce** (5 cross-edges)
- **core +3 dirs · push** (4 cross-edges)
- **core +1 dirs · add** (3 cross-edges)
- **core +2 dirs · toDateStr** (2 cross-edges)
- **core · resolveTokens** (1 cross-edges)
- **core +2 dirs · attributeSessionLevel** (1 cross-edges)
- **core · applyAiCreditRequest** (1 cross-edges)
- **. +1 dirs · removeUserRule** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-4"
smart_context with task: "understand core +2 dirs · getAiCredits", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
