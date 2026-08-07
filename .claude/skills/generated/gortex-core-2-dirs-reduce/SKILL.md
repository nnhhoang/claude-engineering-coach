---
name: gortex-core-2-dirs-reduce
description: "Work in the core +2 dirs · reduce area — 254 symbols across 12 files (71% cohesion)"
---

# core +2 dirs · reduce

254 symbols | 12 files | 71% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-base.ts`
- `core/analyzer-config.ts`
- `core/analyzer-context.ts`
- `core/analyzer-dashboard.ts`
- `core/analyzer-insights.ts`
- `core/analyzer-patterns.ts`
- `core/analyzer.ts`
- `core/formatters.ts`
- `core/metric-engine.ts`
- `core/types/analytics-types.ts`
- `core/types/context-types.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | reduce, flatMap, values |
| `core/analyzer-base.ts` | r, eMap, v, loc, requestLoc |
| `core/analyzer-config.ts` | provisions, computeOverallScore, qualityScore, provisionScore, configScore, ... |
| `core/analyzer-context.ts` | sessionCtx, i, avgFromUsage, limitedCompactions, max, ... |
| `core/analyzer-dashboard.ts` | sessions, elapsedVals, totalReqs, buildHarnessComparisonItem, reqs, ... |
| `core/analyzer-insights.ts` | olderAvg, trendDirection, recentAvg, recent, values, ... |
| `core/analyzer-patterns.ts` | getEstimatedProjectLoc, loc, editLocs, request, estimatedLoc, ... |
| `core/analyzer.ts` | workspaceId, f, getWorkspaceContextSessions, getContextManagement, f |
| `core/formatters.ts` | daily, totalLoc, activeDays, f, totalRequests, ... |
| `core/metric-engine.ts` | getAllMetrics |
| `core/types/analytics-types.ts` | HarnessComparisonItem |
| `core/types/context-types.ts` | SessionTimelineEvent, ContextVerdictThresholds, ContextManagementData, WorkspaceContextSessionsData, SessionContextDetail, ... |

## Entry Points

- `core/analyzer-context.ts::ContextAnalyzer.buildWorkspaceTrend`
- `core/analyzer-context.ts::ContextAnalyzer.buildSessionContextDetail`
- `core/analyzer-context.ts::ContextAnalyzer.buildWeeklyTrend`
- `core/analyzer-dashboard.ts::DashboardAnalyzer.buildHarnessComparisonItem`
- `core/analyzer-context.ts::ContextAnalyzer.analyzeWorkspace`

## Connected Communities

- **core +5 dirs** (54 cross-edges)
- **core +3 dirs · push** (10 cross-edges)
- **core +2 dirs · toDateStr** (7 cross-edges)
- **core +2 dirs · attributeSessionLevel** (4 cross-edges)
- **core +2 dirs · getAiCredits** (2 cross-edges)
- **core +3 dirs · trim** (2 cross-edges)
- **core +2 dirs · includes** (1 cross-edges)
- **core +1 dirs · buildAiCreditBurndownData** (1 cross-edges)
- **core +2 dirs · isArray** (1 cross-edges)
- **core +1 dirs · computeCalendarActivity** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-43"
smart_context with task: "understand core +2 dirs · reduce", format: "gcx"
find_usages with id: "core/analyzer-context.ts::ContextAnalyzer.buildWorkspaceTrend", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
