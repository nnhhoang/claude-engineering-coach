---
name: gortex-core-2-dirs-join
description: "Work in the core +2 dirs · join area — 345 symbols across 17 files (73% cohesion)"
---

# core +2 dirs · join

345 symbols | 17 files | 73% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/cache.ts`
- `core/config-health-helpers.ts`
- `core/helpers.ts`
- `core/log.ts`
- `core/parser-claude.ts`
- `core/parser-codex.ts`
- `core/parser-harnesses.ts`
- `core/parser-opencode.ts`
- `core/parser-vscode-files.ts`
- `core/parser-vscode.ts`
- `core/parser-xcode.ts`
- `core/parser.ts`
- `core/rule-engine-facade.ts`
- `core/rule-engine.ts`
- `core/rule-loader.ts`
- `mcp/analyzer-cache.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | extname, join, existsSync, readdirSync, replace, ... |
| `core/cache.ts` | countDirs, countDirs, results, count, edit, ... |
| `core/config-health-helpers.ts` | scanPersonalSkillFiles, candidate, root, entry, firstLine, ... |
| `core/helpers.ts` | safeDecode, fileUriToPath, s, prefix, extractReasoningEffortFromModelId, ... |
| `core/log.ts` | message, debugCore, detail, scope |
| `core/parser-claude.ts` | projDir, launcherKind, orphanFirstTs, resolved, orphanLastTs, ... |
| `core/parser-codex.ts` | findAllJsonlFiles, filePath, files, full, dirs, ... |
| `core/parser-harnesses.ts` | sessions, sessions, ctx, ctx, ctx, ... |
| `core/parser-opencode.ts` | linuxPath, home, findOpenCodeDirs, dirs |
| `core/parser-vscode-files.ts` | rawLocation, location, cwdMatch, cached, data, ... |
| `core/parser-vscode.ts` | cliLegacy, workspaces, sessions, harness, target, ... |
| `core/parser-xcode.ts` | convDir, machineIds, f, mid, e, ... |
| `core/parser.ts` | T, workItems, task, findLogsDirs, readPromise, ... |
| `core/rule-engine-facade.ts` | RuleEngine.init |
| `core/rule-engine.ts` | registerBuiltinRuleSource, source, id |
| `core/rule-loader.ts` | id, srcRulesDir, registerAllBuiltinRulesAsync, baseDir, srcRulesDir, ... |
| `mcp/analyzer-cache.ts` | override, logDirs |

## Entry Points

- `core/cache.ts::computeDirMetas`
- `core/cache.ts::computeDirMetasAsync`

## Connected Communities

- **core +5 dirs** (37 cross-edges)
- **core +3 dirs · push** (25 cross-edges)
- **core +3 dirs · trim** (20 cross-edges)
- **core +2 dirs · warnCore** (12 cross-edges)
- **core +2 dirs · includes** (11 cross-edges)
- **core +3 dirs · parseAllLogsAsyncDetailed** (6 cross-edges)
- **. +2 dirs · scanDirRecursive** (5 cross-edges)
- **core +2 dirs · attributeSessionLevel** (4 cross-edges)
- **core · parseClaudeSessionFile** (3 cross-edges)
- **core · parseCodexSessionFile** (3 cross-edges)
- **core +1 dirs · str** (3 cross-edges)
- **core +1 dirs · parseXcodeDatabases** (2 cross-edges)
- **core +2 dirs · isArray** (2 cross-edges)
- **core · parseJsonObject** (1 cross-edges)
- **core · processEditOperation** (1 cross-edges)
- **core · parseRawRequest** (1 cross-edges)
- **. +1 dirs · emit** (1 cross-edges)
- **core +3 dirs · getSessions** (1 cross-edges)
- **core · parseOpenCodeSession** (1 cross-edges)
- **core +1 dirs · warmUp** (1 cross-edges)
- **core · parseRule** (1 cross-edges)
- **. +2 dirs · computeInstructionBloatStats** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-122"
smart_context with task: "understand core +2 dirs · join", format: "gcx"
find_usages with id: "core/cache.ts::computeDirMetas", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
