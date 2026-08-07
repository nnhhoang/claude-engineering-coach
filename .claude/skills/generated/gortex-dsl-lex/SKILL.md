---
name: gortex-dsl-lex
description: "Work in the dsl · lex area — 71 symbols across 2 files (88% cohesion)"
---

# dsl · lex

71 symbols | 2 files | 88% cohesion

## When to Use

Use this skill when working on files in:
- `core/dsl/index.ts`
- `core/dsl/lexer.ts`

## Key Files

| File | Symbols |
|------|---------|
| `core/dsl/index.ts` | tokens, e, validateExpression, expr |
| `core/dsl/lexer.ts` | nextIndex, index, index, index, isIdentPart, ... |

## Connected Communities

- **core +5 dirs** (5 cross-edges)
- **core +3 dirs · push** (2 cross-edges)
- **core +3 dirs · trim** (1 cross-edges)
- **dsl +1 dirs · parsePrimary** (1 cross-edges)
- **dsl · skipWhitespace** (1 cross-edges)

## How to Explore

```
get_communities with id: "community-38"
smart_context with task: "understand dsl · lex", format: "gcx"
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
