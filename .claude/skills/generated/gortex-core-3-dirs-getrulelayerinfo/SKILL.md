---
name: gortex-core-3-dirs-getrulelayerinfo
description: "Work in the core +3 dirs · getRuleLayerInfo area — 95 symbols across 8 files (81% cohesion)"
---

# core +3 dirs · getRuleLayerInfo

95 symbols | 8 files | 81% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/dsl/safe-regex.ts`
- `core/metric-engine.ts`
- `core/rule-engine-facade.ts`
- `core/rule-engine.ts`
- `core/rule-loader.ts`
- `core/rule-trust.ts`
- `mcp/trust.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | clear, os, homedir, resolve |
| `core/dsl/safe-regex.ts` | clearRegexCache |
| `core/metric-engine.ts` | clearMetrics |
| `core/rule-engine-facade.ts` | workspaceRoot, RuleEngine.getLayerInfo |
| `core/rule-engine.ts` | source, filePath, clearLayerRules, registerProjectRuleSource, loadBuiltinRules, ... |
| `core/rule-loader.ts` | loadAllMetricLayersAsync, dir, workspaceRoot, builtinDir, personal, ... |
| `core/rule-trust.ts` | clearPending, TrustGate |
| `mcp/trust.ts` | refreshPersonalLayer |

## Entry Points

- `core/rule-loader.ts::loadAllMetricLayersAsync`
- `core/rule-loader.ts::loadAllRuleLayersAsync`

## Connected Communities

- **core +2 dirs · join** (14 cross-edges)
- **core +2 dirs · warnCore** (12 cross-edges)
- **core +3 dirs · push** (2 cross-edges)
- **core +2 dirs · getAiCredits** (2 cross-edges)
- **core +5 dirs** (2 cross-edges)
- **core · parseRule** (2 cross-edges)

## How to Explore

```
get_communities with id: "community-91"
smart_context with task: "understand core +3 dirs · getRuleLayerInfo", format: "gcx"
find_usages with id: "core/rule-loader.ts::loadAllMetricLayersAsync", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
