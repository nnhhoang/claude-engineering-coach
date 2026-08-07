---
name: gortex-core-3-dirs-trim
description: "Work in the core +3 dirs · trim area — 317 symbols across 22 files (71% cohesion)"
---

# core +3 dirs · trim

317 symbols | 22 files | 71% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-insights.ts`
- `core/analyzer-workflows.ts`
- `core/config-health-helpers.ts`
- `core/detector-registry.ts`
- `core/dsl/index.ts`
- `core/dsl/interpreter.ts`
- `core/dsl/safe-regex.ts`
- `core/dsl/types.ts`
- `core/helpers.ts`
- `core/metric-engine.ts`
- `core/parser-claude.ts`
- `core/parser-codex.ts`
- `core/parser-opencode.ts`
- `core/parser-shared.ts`
- `core/parser-vscode.ts`
- `core/parser-xcode.ts`
- `core/redact-secrets.ts`
- `core/rule-parser.ts`
- `core/rule-pipeline.ts`
- `core/spotlight.ts`
- `core/types/rule-types.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | lastIndexOf, parseFloat, trimStart, substring, startsWith, ... |
| `core/analyzer-insights.ts` | msg, session, first, isSpecDriven |
| `core/analyzer-workflows.ts` | raw, normalizePrompt |
| `core/config-health-helpers.ts` | content, frontmatterEnd, body, frontmatter, fullPath, ... |
| `core/detector-registry.ts` | jan1, yearStr, wk, firstMonday, d, ... |
| `core/dsl/index.ts` | expr, tokens, ast, trimmed, parseAggregation, ... |
| `core/dsl/interpreter.ts` | classifyWorkText, m, re, parseRegexFlags, type, ... |
| `core/dsl/safe-regex.ts` | close, body, isNullableBody, b |
| `core/dsl/types.ts` | MetricAggregation, AggregationType, FilterFn |
| `core/helpers.ts` | y, key, cacheReadTokens, sorted, sy, ... |
| `core/metric-engine.ts` | triggered, count, numericValue, sampleRows, evaluateMetric, ... |
| `core/parser-claude.ts` | line, text, userHasText, block, content, ... |
| `core/parser-codex.ts` | projectNameFromCwd, cwd |
| `core/parser-opencode.ts` | directory, projectNameFromDir |
| `core/parser-shared.ts` | filePath, i, shortPath, extractSkillPathsFromText, workspaceName, ... |
| `core/parser-vscode.ts` | filename, stem, normalizeSessionMode, decoded, lastSlash, ... |
| `core/parser-xcode.ts` | dbPath, value, conversationId, sqlQuote, dbPath, ... |
| `core/redact-secrets.ts` | redactSecrets, value, sum, passesLuhn, d, ... |
| `core/rule-parser.ts` | nestedObj, lines, orParts, value, num, ... |
| `core/rule-pipeline.ts` | total, key, resolved, k, mergedRow, ... |
| `core/spotlight.ts` | spotlight, scrubbed, text |
| `core/types/rule-types.ts` | RuleCondition |

## Entry Points

- `core/metric-engine.ts::calibrate`
- `core/helpers.ts::fillMonthRange`
- `core/parser-shared.ts::techFromPath`
- `core/config-health-helpers.ts::isAgentProfileFile`
- `core/parser-shared.ts::shortPath`

## Connected Communities

- **core +5 dirs** (40 cross-edges)
- **core +3 dirs · push** (18 cross-edges)
- **core +2 dirs · join** (18 cross-edges)
- **core +3 dirs · getSessions** (9 cross-edges)
- **core +2 dirs · isArray** (6 cross-edges)
- **core +2 dirs · includes** (6 cross-edges)
- **core +2 dirs · warnCore** (2 cross-edges)
- **dsl +1 dirs · parsePrimary** (2 cross-edges)
- **dsl · lex** (2 cross-edges)
- **dsl · evaluate** (2 cross-edges)
- **dsl · computeAggregation** (1 cross-edges)
- **core +1 dirs · getRulePreviewStats** (1 cross-edges)
- **core +2 dirs · attributeSessionLevel** (1 cross-edges)
- **core +1 dirs · emissionToAntiPattern** (1 cross-edges)
- **core +2 dirs · getAiCreditBurndown** (1 cross-edges)
- **core +3 dirs · getRuleLayerInfo** (1 cross-edges)
- **core +1 dirs · mergeLineContinuations** (1 cross-edges)
- **core +1 dirs · parseXcodeDatabases** (1 cross-edges)
- **core +3 dirs · parseAllLogsAsyncDetailed** (1 cross-edges)
- **core +2 dirs · getAiCredits** (1 cross-edges)
- **core · parseMetric** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-93"
smart_context with task: "understand core +3 dirs · trim", format: "gcx"
find_usages with id: "core/metric-engine.ts::calibrate", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
