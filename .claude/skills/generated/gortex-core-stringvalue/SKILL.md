---
name: gortex-core-stringvalue
description: "Work in the core · stringValue area — 82 symbols across 1 files (84% cohesion)"
---

# core · stringValue

82 symbols | 1 files | 84% cohesion

## When to Use

Use this skill when working on files in:
- `core/parser-codex.ts`

## Key Files

| File | Symbols |
|------|---------|
| `core/parser-codex.ts` | handleUserResponseItem, handleUserMessageEvent, content, handleCodexLine, ts, ... |

## Connected Communities

- **core +3 dirs · push** (11 cross-edges)
- **core · handleTokenCountEvent** (3 cross-edges)
- **core · parseJsonRecord** (2 cross-edges)
- **core +2 dirs · attributeSessionLevel** (2 cross-edges)
- **core +3 dirs · getSessions** (2 cross-edges)
- **core +2 dirs · isArray** (1 cross-edges)
- **core · createRequest** (1 cross-edges)
- **core +1 dirs · str** (1 cross-edges)
- **core +2 dirs · join** (1 cross-edges)
- **core +3 dirs · trim** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-66"
smart_context with task: "understand core · stringValue", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
