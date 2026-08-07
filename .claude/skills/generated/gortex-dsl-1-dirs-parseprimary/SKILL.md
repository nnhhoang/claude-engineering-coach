---
name: gortex-dsl-1-dirs-parseprimary
description: "Work in the dsl +1 dirs · parsePrimary area — 94 symbols across 3 files (94% cohesion)"
---

# dsl +1 dirs · parsePrimary

94 symbols | 3 files | 94% cohesion

## When to Use

Use this skill when working on files in:
- `core/dsl/parser.ts`
- `core/dsl/types.ts`
- `test/dsl-sandbox.test.ts`

## Key Files

| File | Symbols |
|------|---------|
| `core/dsl/parser.ts` | left, right, inner, parseCallOrField, parsePrimary, ... |
| `core/dsl/types.ts` | IDENTIFIER, NOT, LPAREN, GTE, IdentifierNode, ... |
| `test/dsl-sandbox.test.ts` | assertInert, value |

## Connected Communities

- **core +3 dirs · push** (4 cross-edges)
- **core +3 dirs · trim** (1 cross-edges)
- **core +3 dirs · getSessions** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-40"
smart_context with task: "understand dsl +1 dirs · parsePrimary", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
