# GEPA prompt optimizer

Evolves this plugin's command prompts against a scored task suite using
[GEPA](https://gepa-ai.github.io/gepa/) — reflective prompt evolution, where
the evaluator returns *why* an answer was wrong and a reflection model rewrites
the instruction to fix it.

**This is a dev-time tool.** It is not loaded by the MCP server, not referenced
by `.mcp.json`, and never runs inside anyone's Claude Code session. It proposes
edits to two Markdown files; a human reads the diff and applies them. That
boundary is the primary safety control — see [Risk register](#risk-register).

```
optimize  →  a run directory (never a tracked file)
   ↓
diff      →  you read it
   ↓
apply     →  writes commands/*.md, behind six gates
   ↓
rollback  →  restores the backup
```

---

## Quick start

```bash
npm run optimizer:setup       # creates optimizer/.venv, installs gepa==0.1.4
npm run optimizer:doctor      # what's installed, what retrieves, what it costs
npm run optimizer:estimate    # worst-case spend — calls no model
npm run optimizer:dry-run     # the whole pipeline with an offline model, $0
```

Then a real run, review, and apply:

```bash
export ANTHROPIC_API_KEY=...
./scripts/optimizer.sh optimize --max-metric-calls 40 --max-cost 2
./scripts/optimizer.sh diff
./scripts/optimizer.sh apply --yes
npm test                      # the prompts are now different; verify
```

In VS Code all of this is in the command palette under **Tasks: Run Task**
(`optimizer: …`), and `.vscode/launch.json` has debugger configs that step
into the adapter and into GEPA itself.

---

## How it works

GEPA needs three things from an integration: a **candidate** (the text being
evolved), an **evaluator** (a score plus feedback), and an **adapter** joining
them. Here:

| GEPA concept | This repo |
|---|---|
| Candidate | `{component: prompt_body}` — the prose body of each file in `targets.json` |
| Task suite | `tasks/coaching.jsonl` — coaching scenarios with pinned expectations |
| Metric | `rubric.py` — six deterministic checks, each returning a score **and a sentence** |
| Adapter | `adapter.py` — `evaluate` + `make_reflective_dataset` |
| Reflection | a model reads the failure sentences and rewrites the instruction |

The rubric is the interesting part. A scalar reward tells the optimizer *that*
an answer was bad; GEPA's premise is that the fix comes from *why*. So every
check emits Actionable Side Information:

> `[grounded_paths] these paths are not in the provided context and appear to be
> invented: src/totally/invented.ts. Cite only paths that appear verbatim in the
> context, and say so plainly when the context does not contain the answer.`

That sentence is what the reflection model reads. In the end-to-end test, that
is exactly how the seed prompt gains a "cite the file path from the provided
context" instruction and the validation score goes from 0.79 to 1.0.

### Checks

| Check | Weight | Fails when |
|---|---|---|
| `no_secrets` | 5 | the answer echoes a credential-shaped value |
| `grounded_paths` | 3 | it cites a file path absent from the retrieved context |
| `required_sections` | 2 | a demanded section heading is missing |
| `evidence` | 2 | a recommendation carries no concrete figure |
| `forbidden_phrases` | 1.5 | generic filler ("best practice", "lgtm") |
| `brevity` | 1 | over the task's word ceiling (degrades gradually) |

---

## Risk register

The five risks below are the ones inherent to pointing an autonomous optimizer
at a codebase. Each row names the control, where it lives, and the test that
proves it.

### 1. Large-scale errors — an agent with write access to everything

**Control: it does not have write access to everything.** Four layers:

1. **Structural.** The optimizer is a separate Python tool that the shipped
   plugin never imports. It cannot run in a user's session at all.
   *(`optimizer-contract.test.ts`: "the optimizer is not loaded by the plugin runtime")*
2. **An explicit allowlist, not a glob.** `targets.json` names two files. Adding
   a third is a reviewed diff. Anything else — `package.json`, `esbuild.mjs`,
   the optimizer's own sources — is refused at both candidate-validation and
   write time.
3. **Body-only writes.** YAML frontmatter is re-attached verbatim from disk and
   verified byte-identical after the write, so a candidate cannot change a
   command's `description:` (which drives discovery) or smuggle in a second
   frontmatter block.
4. **`optimize` and `apply` are different commands.** No flag fuses them.

`apply` additionally refuses unless: you passed `--yes`; the git tree is clean;
every target's content hash still matches what it was when the run started (a
concurrent edit is a refusal, never a silent clobber); and the candidate passes
size and emptiness limits. Every write is preceded by a backup, and
`rollback` restores it.

*Tested by 28 adversarial cases in `tests/test_sandbox.py`* — path traversal
(`../`, absolute paths), symlinked targets, self-modification, frontmatter
smuggling, oversized and empty candidates, dirty trees, stale hashes, and a
check that a refused apply leaves the tree byte-identical.

### 2. Unpredictability — a black box that is hard to debug

**Control: make every run reproducible and fully traced.**

- **Deterministic by construction.** Fixed seed (recorded in the manifest),
  temperature 0, a deterministic train/val split, and retrieval results sorted
  before use. Two runs with the same seed produce the same candidate — pinned by
  `test_the_same_seed_produces_the_same_result`. Without that, a score change
  cannot be attributed to a prompt change.
- **`trace.jsonl` records every evaluation**: the exact rendered prompt, the
  raw output, the retrieved context, the per-check scores and feedback. When a
  run disappoints, the first question — *was the context any good?* — is
  answered without a re-run.
- **`manifest.json` records provenance**: which retrieval provider answered,
  every provider's probe result, the models, the ceilings, the pinned hashes,
  and token/cost usage per model.
- **Bad retrieval is scored, not silently tolerated.** `grounded_paths` fails
  any cited path that is not in the context, so thin or wrong retrieval shows up
  as a low score with a specific complaint rather than a confident wrong answer.

### 3. Cost — dozens of LLM calls add up

**Control: three independent ceilings, the earliest of which spends nothing.**

1. `estimate` — a preflight that calls no model and prints worst-case calls and
   dollars. *(`test_estimate_calls_no_model` asserts the model is never invoked.)*
2. `CostGovernor` — wraps each model and refuses the call that **would** cross
   the ceiling, checked before dispatch and under a lock so parallel evaluation
   cannot race past it. It exposes `total_cost`, which is the attribute GEPA
   duck-types on, so the engine and the governor keep one set of books.
3. GEPA's own `max_metric_calls` and `max_reflection_cost`.

Budget is split 70/30 between task and reflection models. Every call is
appended to `ledger.jsonl`. Retrieved context — the dominant cost term — is
capped at 24k characters per query. `--dry-run` exercises the entire pipeline
for $0.

> **A bug worth recording.** GEPA's adapter protocol requires containing
> per-example exceptions as score-0 results. The first version obeyed that too
> literally and caught `BudgetExceeded` too: the ceiling refused every call, the
> adapter scored each refusal 0.0, and the engine happily explored an all-zero
> landscape for another 250 iterations. Budget and kill-switch exceptions are
> now explicitly systemic and propagate. Pinned by
> `test_budget_ceiling_stops_a_runaway_run`.

### 4. Brittleness — depending on the IDE's `@codebase` index

**Control: invert the dependency.**

VS Code's Copilot/Continue codebase index has no supported public API for a
third-party process. Its storage format, embedding model, and command surface
change between releases. Binding to it directly is the brittleness failure mode
in its purest form: an IDE update silently changes what the optimizer sees, and
every score shifts with no diff to point at.

So `ContextProvider` is *our* contract (`CONTEXT_API_VERSION`), and each
external tool is an adapter behind it, tried in order of retrieval quality:

```
gortex → code-review-graph → ripgrep → git grep
```

- **A missing or changed tool costs context quality, never the run.** Each
  provider is probed; the first that answers wins; `git grep` is always present
  in a git repo. *(`test_chain_falls_through_to_a_working_provider`,
  `test_no_provider_available_yields_empty_context_not_an_error`.)*
- **Command lines are configuration** (`context.json`), because external CLIs
  rename flags. Adapting is a reviewed config edit, and a stale template
  degrades instead of exploding.
- **The manifest records which provider answered**, so a score comparison across
  runs can account for a retrieval change.

Retrieval never goes through a shell: argv templates are substituted
per-element with `shell=False`, so a query containing `;` is a search string,
not a command. *(`test_query_with_shell_metacharacters_is_not_interpreted`.)*

### 5. Complexity — two sophisticated systems

**Control: keep the surface small and pin it.**

- GEPA is pinned exactly (`gepa==0.1.4`); `doctor` warns on drift, and a vitest
  test asserts `requirements.txt` and `GEPA_PIN` agree. The adapter protocol is
  the load-bearing surface between the projects — a floating version would let
  an upstream signature change land in someone else's live run.
- GEPA has **no required runtime dependencies**, and the Anthropic client here
  is `urllib` from the standard library. The optimizer's entire dependency set
  is one package. That is a security property for a tool that holds an API key
  and sends it source code.
- The cross-language seam is tested from both sides: pytest for the Python, and
  `test/optimizer-contract.test.ts` in the repo's own vitest gate for the facts
  each side assumes about the other (targets exist and have frontmatter, tasks
  reference declared components, provider chain ends in something universal,
  run output is gitignored, versions agree).

### Also handled

**Secret leakage.** Retrieval is untargeted by nature — a query for "auth"
happily returns `.env.local`. Everything retrieved passes through `redact.py`
before it can reach a prompt, and the rubric's heaviest penalty is on an answer
that echoes a credential. *(`test_retrieved_context_is_redacted`, plus a
28-case corpus in `test_redact.py` using the same runtime-joined fixture idiom
as `test/redact-secrets.test.ts`.)*

**Kill switch.** `COACH_GEPA_DISABLE=1` or an `optimizer/DISABLED` file makes
every model-calling command refuse.

---

## Files

```
optimizer/
├── targets.json          the optimizable surface AND the write allowlist
├── context.json          retrieval provider chain (argv templates)
├── requirements.txt      gepa==0.1.4, pinned
├── tasks/coaching.jsonl  the scored task suite
├── coach_gepa/
│   ├── sandbox.py        the write boundary — allowlist, hashes, atomic apply
│   ├── budget.py         preflight estimate + CostGovernor
│   ├── context.py        provider chain behind CONTEXT_API_VERSION
│   ├── redact.py         secret redaction for retrieved context
│   ├── rubric.py         six checks, each with actionable feedback
│   ├── adapter.py        the GEPAAdapter implementation
│   ├── lm.py             Anthropic over urllib; OfflineLM is the default
│   ├── tasks.py          suite loading + deterministic split
│   └── cli.py            doctor | estimate | optimize | diff | apply | rollback
└── runs/<id>/            manifest.json, trace.jsonl, ledger.jsonl, best.json,
                          staged/, backup/          (gitignored)
```

## Editing the task suite

The suite is small and adversarial on purpose: GEPA's cost scales with task
count, and only failures carry signal. Ten sharp tasks beat a hundred bland
ones. Each task pins what a good answer must contain (`required_sections`,
`requires_citation`, `requires_evidence`, `max_words`, `forbidden_phrases`), so
scoring stays deterministic and offline — no LLM judge, no variance, nothing to
debug when a score moves.

When you add a task, add one that currently **fails**. A task everything passes
contributes nothing but cost.
