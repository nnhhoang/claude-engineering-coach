---
description: Save an insight to persistent memory, or recall what past sessions learned (powered by agentmemory)
argument-hint: "[save <insight> | <query>, default: recall context for this project]"
---

Persistent memory for `$ARGUMENTS` via the agentmemory MCP server.

1. Check whether the agentmemory tools (`memory_save`, `memory_recall`, `memory_smart_search`) are available in this session.
   - If they are not, present these as friendly setup steps and STOP — do not treat it as an error: `npm install -g @agentmemory/agentmemory`, run `agentmemory` once to start the local service, then `/mcp` to confirm the `agentmemory` server shows connected.
2. If the arguments start with `save`: call `memory_save` with the rest as the memory content, tagged with the current project path and a one-line note on what task produced the insight. Confirm what was saved.
3. Otherwise treat the arguments as a query (default: this project's name plus the currently active task) and call `memory_smart_search`. Present the top hits compactly — the insight, when it was learned, and which session it came from. Drop low-relevance results instead of padding the list.
4. Close with one line: the live memory viewer runs at `http://localhost:3113` while the agentmemory service is up, and memory is captured automatically once its hooks are installed (`agentmemory install`).
