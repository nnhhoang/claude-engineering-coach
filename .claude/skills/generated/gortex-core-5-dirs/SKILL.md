---
name: gortex-core-5-dirs
description: "Work in the core +5 dirs area — 704 symbols across 27 files (69% cohesion)"
---

# core +5 dirs

704 symbols | 27 files | 69% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-base.ts`
- `core/analyzer-config.ts`
- `core/analyzer-consumption.ts`
- `core/analyzer-context.ts`
- `core/analyzer-dashboard.ts`
- `core/analyzer-flow.ts`
- `core/analyzer-images.ts`
- `core/analyzer-insights.ts`
- `core/analyzer-patterns.ts`
- `core/analyzer-production.ts`
- `core/analyzer-timeline.ts`
- `core/analyzer-workflows.ts`
- `core/analyzer.ts`
- `core/cache.ts`
- `core/detectors/scoring.ts`
- `core/dsl/safe-regex.ts`
- `core/formatters.ts`
- `core/helpers.ts`
- `core/rule-engine-facade.ts`
- `core/rule-engine.ts`
- `core/summary-export.ts`
- `core/types/analytics-types.ts`
- `core/types/config-types.ts`
- `core/types/context-types.ts`
- `core/types/insights-types.ts`
- `mcp/tool-defs.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | sort, slice, set, writeFile, from, ... |
| `core/analyzer-base.ts` | s, requestSessionMap, reqs, AnalyzerBase, workspaceId, ... |
| `core/analyzer-config.ts` | f, fileRefRate, withTools, instructionRate, staleDetails, ... |
| `core/analyzer-consumption.ts` | hDay, workspaceMap, buildTokenCoverageByWorkspace, ws, harness, ... |
| `core/analyzer-context.ts` | details, r, s, s, sessions, ... |
| `core/analyzer-dashboard.ts` | r, harnessNames, lastActivity, stringifyFieldValue, s, ... |
| `core/analyzer-flow.ts` | allFollowUps, buildFlowDays, hourlyFlow, deepFlowDays, totalDays, ... |
| `core/analyzer-images.ts` | byWorkspace, wsId, ImageAnalyzer, models, journeys, ... |
| `core/analyzer-insights.ts` | getPromptMaturity, featureUsage, getSustainablePace, block, scoreToGrade, ... |
| `core/analyzer-patterns.ts` | totalOccurrences, sessions, file, projects, codeBlock, ... |
| `core/analyzer-production.ts` | loc, addDailyGroupLoc, wsArr, model, dailyWsAi, ... |
| `core/analyzer-timeline.ts` | e, r, d, weeklyVol, sortedWeeks, ... |
| `core/analyzer-workflows.ts` | ws, WorkflowAnalyzer, bucket, topWorkspaces, rec, ... |
| `core/analyzer.ts` | getProjectOverview, config, context, consumption, timeline, ... |
| `core/cache.ts` | saveCacheData, meta, e, fallbackWrite, json, ... |
| `core/detectors/scoring.ts` | weekReqs, reqs, d, reqs, count, ... |
| `core/dsl/safe-regex.ts` | prefix, firstToken, body, branch |
| `core/formatters.ts` | pctChange, analyzer, formatCredits, analyzer, n, ... |
| `core/helpers.ts` | thu, wk, yr, isoWeek, d |
| `core/rule-engine-facade.ts` | RuleEngine.getRules |
| `core/rule-engine.ts` | getAllRules, r, project, r, builtin, ... |
| `core/summary-export.ts` | activeDates, input, renderSummaryJson, report, buildTopLanguages, ... |
| `core/types/analytics-types.ts` | WorkflowOptimizationData, WorkspaceBreakdown, ParserCoverageData, ProjectOverviewData, OccurrenceDetail, ... |
| `core/types/config-types.ts` | ContextProvisionScore |
| `core/types/context-types.ts` | FlowStateData, FlowSession, FlowDay |
| `core/types/insights-types.ts` | ProductionReviewData, PromptMaturityData, MigrationReadinessData, InsightsData, SpecDrivenData, ... |
| `mcp/tool-defs.ts` | Runner |

## Entry Points

- `core/analyzer-config.ts::ConfigAnalyzer.computeContextProvisionByHarness`
- `core/analyzer-context.ts::ContextAnalyzer.detectContextAntiPatterns`
- `core/dsl/safe-regex.ts::firstToken`
- `core/summary-export.ts::buildSummaryExportFromAnalyzer`
- `core/analyzer-patterns.ts::PatternsAnalyzer.buildAntiPatternResult`

## Connected Communities

- **core +3 dirs · push** (39 cross-edges)
- **core +2 dirs · reduce** (39 cross-edges)
- **core +2 dirs · attributeSessionLevel** (27 cross-edges)
- **core +2 dirs · getAiCredits** (20 cross-edges)
- **core +3 dirs · trim** (17 cross-edges)
- **core +2 dirs · toDateStr** (14 cross-edges)
- **core +1 dirs · add** (12 cross-edges)
- **core +3 dirs · getSessions** (8 cross-edges)
- **core +2 dirs · includes** (5 cross-edges)
- **core +1 dirs · pickCanonical** (3 cross-edges)
- **core +2 dirs · getRecommendations** (2 cross-edges)
- **core +2 dirs · isArray** (2 cross-edges)
- **core +2 dirs · join** (2 cross-edges)
- **core · buildRegistry** (2 cross-edges)
- **core +3 dirs · getRuleLayerInfo** (1 cross-edges)
- **core · getWorkLifeBalance** (1 cross-edges)
- **core +1 dirs · buildAiCreditBurndownData** (1 cross-edges)
- **core · buildFlowSession** (1 cross-edges)
- **core +1 dirs · getProjectTimePattern** (1 cross-edges)
- **core +1 dirs · getParserPreview** (1 cross-edges)
- **core +2 dirs · getAiCreditBurndown** (1 cross-edges)
- **core +1 dirs · warmUp** (1 cross-edges)
- **core · loadProjectRules** (1 cross-edges)
- **. +1 dirs · emit** (1 cross-edges)
- **core +1 dirs · getIntentClassification** (1 cross-edges)
- **core +1 dirs · computeFocusHeatmap** (1 cross-edges)
- **core +2 dirs · warnCore** (1 cross-edges)
- **detectors +1 dirs** (1 cross-edges)
- **core · getSummaryExportFilenames** (1 cross-edges)
- **core · getCached** (1 cross-edges)
- **core · parseRule** (1 cross-edges)
- **core +1 dirs · saveSidebarStats** (1 cross-edges)
- **dsl · isNullableBranch** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-15"
smart_context with task: "understand core +5 dirs", format: "gcx"
find_usages with id: "core/analyzer-config.ts::ConfigAnalyzer.computeContextProvisionByHarness", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
