---
name: gortex-core-1-dirs-str
description: "Work in the core +1 dirs · str area — 94 symbols across 3 files (83% cohesion)"
---

# core +1 dirs · str

94 symbols | 3 files | 83% cohesion

## When to Use

Use this skill when working on files in:
- `core/helpers.ts`
- `core/parser-vscode-cli.ts`
- `core/types/session-types.ts`

## Key Files

| File | Symbols |
|------|---------|
| `core/helpers.ts` | raw, s, canonicalizeReasoningEffort |
| `core/parser-vscode-cli.ts` | state, parsed, userTs, turn, harnessName, ... |
| `core/types/session-types.ts` | CompactionEvent |

## Connected Communities

- **core +2 dirs · join** (4 cross-edges)
- **core +3 dirs · trim** (4 cross-edges)
- **core +1 dirs · add** (3 cross-edges)
- **core +2 dirs · isArray** (3 cross-edges)
- **core +3 dirs · push** (3 cross-edges)
- **core +1 dirs · addModelUsage** (2 cross-edges)
- **core +5 dirs** (2 cross-edges)
- **core · createRequest** (1 cross-edges)
- **core +3 dirs · getSessions** (1 cross-edges)
- **core +2 dirs · attributeSessionLevel** (1 cross-edges)
- **core · parseCodexSessionFile** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-71"
smart_context with task: "understand core +1 dirs · str", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
