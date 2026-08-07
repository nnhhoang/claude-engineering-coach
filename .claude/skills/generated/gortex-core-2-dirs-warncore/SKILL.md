---
name: gortex-core-2-dirs-warncore
description: "Work in the core +2 dirs · warnCore area — 110 symbols across 11 files (67% cohesion)"
---

# core +2 dirs · warnCore

110 symbols | 11 files | 67% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `core/cache.ts`
- `core/detector-registry.ts`
- `core/dsl/safe-regex.ts`
- `core/log.ts`
- `core/metric-engine.ts`
- `core/parser-shared.ts`
- `core/rule-engine-facade.ts`
- `core/rule-loader.ts`
- `core/rule-pipeline.ts`
- `core/rule-trust.ts`

## Key Files

| File | Symbols |
|------|---------|
| `` | readFileSync, all |
| `core/cache.ts` | loadSidebarStats, raw, SidebarStats |
| `core/detector-registry.ts` | runEmitters, skipIdeDetectors, reqs, rules, rule, ... |
| `core/dsl/safe-regex.ts` | cached, re, key, pattern, flags, ... |
| `core/log.ts` | message, detail, warnCore, scope |
| `core/metric-engine.ts` | metric, MetricDefinition, registerMetric |
| `core/parser-shared.ts` | session, stat, result, e, readFileSafe, ... |
| `core/rule-engine-facade.ts` | reqs, sessions, RuleEngine.runEmittersOnly, skipIdeDetectors |
| `core/rule-loader.ts` | setWorkspaceTrustProvider, loadMetricsFromDir, trustGate, source, count, ... |
| `core/rule-pipeline.ts` | resolvedParent, allRules, visited, resolveInheritance, parent, ... |
| `core/rule-trust.ts` | onBlocked, content, entry, approvals, TrustLayer, ... |

## Connected Communities

- **core +2 dirs · join** (15 cross-edges)
- **core +5 dirs** (14 cross-edges)
- **core +1 dirs · add** (4 cross-edges)
- **core · parseMetric** (2 cross-edges)
- **core +2 dirs · attributeSessionLevel** (2 cross-edges)
- **core +2 dirs · executePipeline** (1 cross-edges)
- **. +1 dirs · emit** (1 cross-edges)
- **dsl · isLikelySafe** (1 cross-edges)
- **core +2 dirs · getAiCredits** (1 cross-edges)
- **core +3 dirs · trim** (1 cross-edges)
- **core +1 dirs · trustApprove** (1 cross-edges)
- **core +2 dirs · isArray** (1 cross-edges)
- **core +2 dirs · getRecommendations** (1 cross-edges)
- **. +2 dirs · scanDirRecursive** (1 cross-edges)
- **core +3 dirs · parseAllLogsAsyncDetailed** (1 cross-edges)
- **core +1 dirs · pickCanonical** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-50"
smart_context with task: "understand core +2 dirs · warnCore", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
