---
description: Harness map, skill ROI, and a graded health score for a project (powered by skill-map)
argument-hint: "[project path, default: current directory]"
---

Produce the harness-map dashboard for the project at `$ARGUMENTS` (default: the current working directory, as an absolute path).

1. Call `coach_harnessHealth` with `workspaceRoot` set to that absolute path.
   - If the response's `status.state` is not `ready`, present the `status.guidance` verbatim as friendly setup steps and STOP -- do not treat it as an error.
2. Call `coach_skillRoi` and `coach_mapIssues` with the same `workspaceRoot`.
3. Present, terminal-friendly:
   1. **Health**: the letter grade and score, then the three breakdown rows (map hygiene / usage efficiency / adoption) each with its one-line detail.
   2. **Top actions**: the `topActions` list verbatim -- these are the sell.
   3. **Skill ROI**: a compact table of the rows -- name, kind, tokens, invocations, last used, verdict. Bold the `dead-weight` rows and lead with the reclaimable total (`totals.dormantTokens` tokens recoverable).
   4. **Map issues**: error-severity issues with their suggested fixes; summarize warnings in one line.
4. Close with one line: deeper views live in `sm` (run `sm` in the project for the live web UI) and `/coach:improve` for behavioral coaching.
