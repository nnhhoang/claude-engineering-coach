---
name: gortex-core-3-dirs-parsealllogsasyncdetailed
description: "Work in the core +3 dirs · parseAllLogsAsyncDetailed area — 293 symbols across 14 files (77% cohesion)"
---

# core +3 dirs · parseAllLogsAsyncDetailed

293 symbols | 14 files | 77% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/analyzer-config.ts`
- `core/cache.ts`
- `core/detector-registry.ts`
- `core/parse-worker.ts`
- `core/parser-harnesses.ts`
- `core/parser-shared.ts`
- `core/parser-vscode.ts`
- `core/parser.ts`
- `core/rule-trust.ts`
- `core/schemas.ts`
- `core/types/session-types.ts`
- `core/warm-up-worker.ts`
- `mcp/analyzer-cache.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | allSettled, basename, delete, size |
| `core/analyzer-config.ts` | workspaces, constructor, editLocIndex, sharedMap, sessions |
| `core/cache.ts` | sessionSourceIndex, key, getMemoryCache, ParseResult, e, ... |
| `core/detector-registry.ts` | DetectorContext |
| `core/parse-worker.ts` | ProgressMessage |
| `core/parser-harnesses.ts` | harness, ctx, HarnessCollectionContext, workspaces, WorkspaceMap, ... |
| `core/parser-shared.ts` | ParseContext |
| `core/parser-vscode.ts` | dirs, logsDir, scanVsCodeDirs, totalDirs, logsDirs, ... |
| `core/parser.ts` | harness, workspaces, editLocIndex, result, total, ... |
| `core/rule-trust.ts` | removePending, filePath |
| `core/schemas.ts` | validateSessions, valid, source, result, s, ... |
| `core/types/session-types.ts` | Session, Workspace, SessionEndReason |
| `core/warm-up-worker.ts` | WarmUpWorkerRequest |
| `mcp/analyzer-cache.ts` | result, getAnalyzer |

## Entry Points

- `core/parser.ts::processWorkspaces`
- `core/parser.ts::parseAllLogsAsyncDetailed`

## Connected Communities

- **core +5 dirs** (20 cross-edges)
- **core +2 dirs · join** (16 cross-edges)
- **core +3 dirs · push** (12 cross-edges)
- **core +1 dirs · add** (6 cross-edges)
- **core +2 dirs · attributeSessionLevel** (5 cross-edges)
- **core +2 dirs · warnCore** (5 cross-edges)
- **core +2 dirs · includes** (4 cross-edges)
- **core · processWorkspaceEntryAsync** (3 cross-edges)
- **core +1 dirs · parseXcodeDatabases** (2 cross-edges)
- **. +2 dirs · scanDirRecursive** (2 cross-edges)
- **core +3 dirs · getRuleLayerInfo** (2 cross-edges)
- **core +2 dirs · getAiCredits** (2 cross-edges)
- **core +2 dirs · getRecommendations** (1 cross-edges)
- **core +3 dirs · trim** (1 cross-edges)
- **core · parseXcodeDatabasesAsync** (1 cross-edges)
- **core +2 dirs · isArray** (1 cross-edges)
- **core +1 dirs · str** (1 cross-edges)
- **core +2 dirs · getAiCreditBurndown** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-86"
smart_context with task: "understand core +3 dirs · parseAllLogsAsyncDetailed", format: "gcx"
find_usages with id: "core/parser.ts::processWorkspaces", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
