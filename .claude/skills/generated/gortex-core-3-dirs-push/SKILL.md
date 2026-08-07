---
name: gortex-core-3-dirs-push
description: "Work in the core +3 dirs · push area — 191 symbols across 17 files (62% cohesion)"
---

# core +3 dirs · push

191 symbols | 17 files | 62% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-config.ts`
- `core/analyzer-consumption.ts`
- `core/analyzer-context.ts`
- `core/analyzer-flow.ts`
- `core/analyzer-insights.ts`
- `core/analyzer-timeline.ts`
- `core/config-health-helpers.ts`
- `core/dsl/safe-regex.ts`
- `core/metric-engine.ts`
- `core/parser-codex.ts`
- `core/parser-opencode.ts`
- `core/parser-shared.ts`
- `core/parser-vscode.ts`
- `core/rule-parser.ts`
- `core/summary-export.ts`
- `core/types/context-types.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | push, resolve, tmpdir |
| `core/analyzer-config.ts` | hasAnySkills, earned, withAgents, withPrompts, devcontainerFound, ... |
| `core/analyzer-consumption.ts` | daysInMonth, buildAiCreditBurndownSeries, value, dailyTokens, total, ... |
| `core/analyzer-context.ts` | requestIndex, status, workspaces, item, previousStatus, ... |
| `core/analyzer-flow.ts` | peakHour, overallScore, hourlyFlow, shortBlockDays, sessions, ... |
| `core/analyzer-insights.ts` | hasCode, constraints, reqs, lateNightRate, issues, ... |
| `core/analyzer-timeline.ts` | dayGroups, r, dayEndHours, reqs, avgEnd, ... |
| `core/config-health-helpers.ts` | lines, f, f, hasClaudeMd, imperativeCount, ... |
| `core/dsl/safe-regex.ts` | i, splitTopLevelBranches, branches, depth, ch, ... |
| `core/metric-engine.ts` | lines, cal, serializeCalibration |
| `core/parser-codex.ts` | skillPath, args, part, v, key, ... |
| `core/parser-opencode.ts` | part, input, data, content, toolLower, ... |
| `core/parser-shared.ts` | appdata, getTrustedRoots, home, tmpDir, roots |
| `core/parser-vscode.ts` | p, inner, parts, ResponsePart, extractResponseText, ... |
| `core/rule-parser.ts` | v, v, lines, k, v, ... |
| `core/summary-export.ts` | value, renderSummaryMarkdown, summarizeFilter, report, suggestion, ... |
| `core/types/context-types.ts` | AgenticReadinessSignal, AgenticReadinessScore |

## Entry Points

- `core/summary-export.ts::renderSummaryMarkdown`
- `core/metric-engine.ts::serializeCalibration`
- `core/rule-parser.ts::serializeRule`
- `core/analyzer-config.ts::ConfigAnalyzer.computeAgenticReadiness`
- `core/config-health-helpers.ts::checkMarkdownQuality`

## Connected Communities

- **core +5 dirs** (32 cross-edges)
- **core +3 dirs · trim** (13 cross-edges)
- **core +2 dirs · isArray** (8 cross-edges)
- **core +2 dirs · join** (7 cross-edges)
- **core +2 dirs · reduce** (6 cross-edges)
- **core +2 dirs · getAiCredits** (3 cross-edges)
- **core +2 dirs · attributeSessionLevel** (3 cross-edges)
- **core +2 dirs · getRecommendations** (2 cross-edges)
- **core +1 dirs · pickCanonical** (1 cross-edges)
- **core · extractSkillsFromToolCalls** (1 cross-edges)
- **core · serializeCondition** (1 cross-edges)
- **core +3 dirs · getSessions** (1 cross-edges)
- **core +2 dirs · toDateStr** (1 cross-edges)
- **dsl · isNullableBranch** (1 cross-edges)
- **. +2 dirs · scanDirRecursive** (1 cross-edges)
- **. +2 dirs · computeInstructionBloatStats** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-96"
smart_context with task: "understand core +3 dirs · push", format: "gcx"
find_usages with id: "core/summary-export.ts::renderSummaryMarkdown", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
