---
name: gortex-core-2-dirs-getaicreditburndown
description: "Work in the core +2 dirs · getAiCreditBurndown area — 80 symbols across 4 files (75% cohesion)"
---

# core +2 dirs · getAiCreditBurndown

80 symbols | 4 files | 75% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-consumption.ts`
- `core/analyzer.ts`
- `core/types/analytics-types.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | padStart |
| `core/analyzer-consumption.ts` | daysUntilExhaustion, yr, dailyReqs, status, running, ... |
| `core/analyzer.ts` | config, getAiCreditBurndown, f, getBurndown, config, ... |
| `core/types/analytics-types.ts` | BurndownData, AiCreditBurndownData, BurndownConfig |

## Connected Communities

- **core +5 dirs** (9 cross-edges)
- **core +3 dirs · push** (5 cross-edges)
- **core +3 dirs · trim** (4 cross-edges)
- **core +2 dirs · getAiCredits** (2 cross-edges)
- **core +2 dirs · reduce** (2 cross-edges)
- **core +1 dirs · buildAiCreditBurndownData** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-5"
smart_context with task: "understand core +2 dirs · getAiCreditBurndown", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
