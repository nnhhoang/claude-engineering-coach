---
name: gortex-core-2-dirs-isarray
description: "Work in the core +2 dirs · isArray area — 139 symbols across 10 files (69% cohesion)"
---

# core +2 dirs · isArray

139 symbols | 10 files | 69% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-config.ts`
- `core/cache.ts`
- `core/config-health-helpers.ts`
- `core/dsl/interpreter.ts`
- `core/parse-worker.ts`
- `core/parser-shared.ts`
- `core/parser-vscode-files.ts`
- `core/rule-parser.ts`
- `core/warm-up-worker.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | isInteger, filter, some, isArray |
| `core/analyzer-config.ts` | daysSinceUpdate, activity, lastActivityTs, harness, workspaceName, ... |
| `core/cache.ts` | readSerializedCachePayload, value |
| `core/config-health-helpers.ts` | files, hasSkills, allCompact, files, hasPrompts, ... |
| `core/dsl/interpreter.ts` | outliers, s, hostedTerminalReqs, hasSubAgents, topFiles, ... |
| `core/parse-worker.ts` | parseWorkerRequest, msg, handler, ParseWorkerRequest, candidate, ... |
| `core/parser-shared.ts` | detectDevcontainerFromRequests, r, f, requests, tc, ... |
| `core/parser-vscode-files.ts` | e, value, reconstructFromJsonl, fpath, line, ... |
| `core/rule-parser.ts` | k, rawThresholds, fileTypes, ParsedFrontmatter, v, ... |
| `core/warm-up-worker.ts` | isWarmUpWorkerRequest, request, value |

## Entry Points

- `core/dsl/interpreter.ts::computeContextGaps`

## Connected Communities

- **core +5 dirs** (10 cross-edges)
- **core +3 dirs · push** (10 cross-edges)
- **core +3 dirs · trim** (7 cross-edges)
- **dsl +1 dirs · toNum** (5 cross-edges)
- **core +2 dirs · includes** (3 cross-edges)
- **core +2 dirs · attributeSessionLevel** (3 cross-edges)
- **core +3 dirs · parseAllLogsAsyncDetailed** (2 cross-edges)
- **core +2 dirs · warnCore** (2 cross-edges)
- **core +2 dirs · getAiCredits** (1 cross-edges)
- **. +2 dirs · scanDirRecursive** (1 cross-edges)
- **core +2 dirs · toDateStr** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-32"
smart_context with task: "understand core +2 dirs · isArray", format: "gcx"
find_usages with id: "core/dsl/interpreter.ts::computeContextGaps", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
