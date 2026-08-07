"""Codebase retrieval behind a stable, versioned interface.

**Why not bind to the IDE's `@codebase` index.** VS Code's Copilot/Continue
codebase index is an internal feature: there is no supported public API for a
third-party process to query it, and its storage format, embedding model, and
command surface all change between releases. Depending on it directly is the
brittleness failure mode — an IDE update silently changes what the optimizer
sees, and every score shifts underneath you with no diff to point at.

So the dependency is inverted. `ContextProvider` is *our* contract
(`CONTEXT_API_VERSION`), and each external tool is an adapter behind it, tried
in order of retrieval quality:

    1. gortex               symbol graph, call chains       (PR #7)
    2. code-review-graph    tree-sitter graph, blast radius (PR #6)
    3. ripgrep              lexical search, near-universal
    4. git grep             lexical search, always present in a repo

Consequences that matter:

- **Degradation, not breakage.** If a tool is missing or its CLI changed, its
  probe fails and the chain falls through. A run always completes; it just
  completes with weaker context, and the manifest says so.
- **Command templates are configuration, not code.** External CLIs evolve.
  `optimizer/context.json` holds the argv template for each provider, so
  adapting to an upstream flag rename is a config edit reviewed in a diff, not
  a code change — and a wrong template degrades instead of exploding.
- **Every run records which provider answered.** When a candidate scores badly,
  the first question is "was the context any good?", and the manifest answers
  it without a re-run.

Retrieval output is deterministic (sorted, capped) so two runs with the same
seed see the same context, and every snippet passes through `redact()` before
it can reach a model.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from .redact import redact

CONTEXT_API_VERSION = 1

DEFAULT_TIMEOUT_S = 20
MAX_SNIPPETS = 40
MAX_SNIPPET_CHARS = 800
MAX_TOTAL_CHARS = 24_000
"""Hard ceiling on retrieved context per query. Context size is the dominant
term in task-LM cost, so this is a budget control as much as a safety one."""

_SKIP_DIRS = frozenset({".git", "node_modules", "dist", ".venv", "runs", "__pycache__"})


@dataclass(frozen=True)
class Snippet:
    path: str
    line: int
    text: str
    provider: str

    def render(self) -> str:
        return f"{self.path}:{self.line}: {self.text}"


@dataclass
class ProbeResult:
    provider: str
    available: bool
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"provider": self.provider, "available": self.available, "detail": self.detail}


class ContextProvider(Protocol):
    name: str

    def probe(self) -> ProbeResult: ...

    def retrieve(self, query: str, limit: int) -> list[Snippet]: ...


def _run(argv: list[str], cwd: Path, timeout: int = DEFAULT_TIMEOUT_S) -> tuple[int, str]:
    """Run a retrieval command with every dangerous default turned off.

    No shell (so a query string can never become an injection), a timeout (so a
    hung index cannot stall a run), and output truncation at the source.
    """
    try:
        proc = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            shell=False,
            env={**os.environ, "GIT_PAGER": "cat", "PAGER": "cat"},
        )
    except subprocess.TimeoutExpired:
        return 124, ""
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, str(exc)
    return proc.returncode, proc.stdout[: MAX_TOTAL_CHARS * 4]


def _parse_grep_lines(stdout: str, provider: str, limit: int) -> list[Snippet]:
    """Parse `path:line:text`, the common output shape of every provider here."""
    snippets: list[Snippet] = []
    for raw in stdout.splitlines():
        parts = raw.split(":", 2)
        if len(parts) != 3:
            continue
        path, line_no, text = parts
        if not line_no.strip().isdigit():
            continue
        if any(part in _SKIP_DIRS for part in Path(path).parts):
            continue
        snippets.append(
            Snippet(
                path=path.strip(),
                line=int(line_no),
                text=redact(text.strip())[:MAX_SNIPPET_CHARS],
                provider=provider,
            )
        )
        if len(snippets) >= limit:
            break
    return snippets


@dataclass
class CommandProvider:
    """A provider driven entirely by a configured argv template.

    `argv_template` uses `{query}` and `{limit}` placeholders. Substitution is
    per-element, never through a shell, so a query containing shell
    metacharacters is passed as one literal argument.
    """

    name: str
    binary: str
    argv_template: list[str]
    probe_argv: list[str] = field(default_factory=lambda: ["--version"])
    repo_root: Path = field(default_factory=Path.cwd)
    enabled: bool = True

    def probe(self) -> ProbeResult:
        if not self.enabled:
            return ProbeResult(self.name, False, "disabled in context.json")
        if shutil.which(self.binary) is None:
            return ProbeResult(self.name, False, f"{self.binary} not on PATH")
        code, _ = _run([self.binary, *self.probe_argv], self.repo_root, timeout=10)
        if code != 0:
            return ProbeResult(
                self.name, False, f"{self.binary} {' '.join(self.probe_argv)} exited {code}"
            )
        return ProbeResult(self.name, True, shutil.which(self.binary) or "")

    def retrieve(self, query: str, limit: int) -> list[Snippet]:
        argv = [
            self.binary,
            *[part.replace("{query}", query).replace("{limit}", str(limit)) for part in self.argv_template],
        ]
        code, stdout = _run(argv, self.repo_root)
        if code not in (0, 1):  # 1 == "no matches" for grep-family tools
            return []
        return _parse_grep_lines(stdout, self.name, limit)


def default_providers(repo_root: Path, config: dict[str, Any] | None = None) -> list[CommandProvider]:
    """Build the provider chain, honouring `optimizer/context.json` overrides."""
    config = config or {}
    overrides: dict[str, Any] = config.get("providers", {})

    def spec(name: str, binary: str, argv: list[str], probe: list[str]) -> CommandProvider:
        override = overrides.get(name, {})
        return CommandProvider(
            name=name,
            binary=override.get("binary", binary),
            argv_template=override.get("argv", argv),
            probe_argv=override.get("probe", probe),
            repo_root=repo_root,
            enabled=override.get("enabled", True),
        )

    return [
        # Graph-aware providers first: they return the symbols that matter
        # rather than every lexical hit. Their argv templates are the most
        # likely to drift, which is exactly why they are configuration.
        spec("gortex", "gortex", ["search", "{query}", "--format", "grep", "--limit", "{limit}"], ["--version"]),
        spec(
            "code-review-graph",
            "code-review-graph",
            ["query", "{query}", "--format", "grep", "--limit", "{limit}"],
            ["--version"],
        ),
        spec(
            "ripgrep",
            "rg",
            ["--line-number", "--no-heading", "--max-count", "3", "--max-columns", "300", "-i", "{query}"],
            ["--version"],
        ),
        spec("git-grep", "git", ["grep", "-n", "-I", "-i", "-e", "{query}"], ["--version"]),
    ]


class CodebaseContext:
    """Resolves a working provider once, then answers retrieval queries."""

    def __init__(self, repo_root: Path, providers: list[CommandProvider] | None = None) -> None:
        self.repo_root = repo_root.resolve()
        config = self._load_config()
        self.providers = providers if providers is not None else default_providers(self.repo_root, config)
        self.probes: list[ProbeResult] = []
        self.active: CommandProvider | None = None

    def _load_config(self) -> dict[str, Any]:
        path = self.repo_root / "optimizer" / "context.json"
        if not path.is_file():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def resolve(self) -> CommandProvider | None:
        """Probe the chain in order and keep the first provider that answers."""
        self.probes = []
        for provider in self.providers:
            result = provider.probe()
            self.probes.append(result)
            if result.available and self.active is None:
                self.active = provider
        return self.active

    def retrieve(self, query: str, limit: int = 12) -> list[Snippet]:
        if self.active is None:
            self.resolve()
        if self.active is None:
            return []
        limit = min(limit, MAX_SNIPPETS)
        snippets = self.active.retrieve(query, limit)

        # Deterministic ordering: identical inputs must produce identical
        # context, or a score regression cannot be attributed to the prompt.
        snippets.sort(key=lambda s: (s.path, s.line))

        capped: list[Snippet] = []
        total = 0
        for snippet in snippets:
            if total + len(snippet.text) > MAX_TOTAL_CHARS:
                break
            capped.append(snippet)
            total += len(snippet.text)
        return capped

    def render(self, snippets: list[Snippet]) -> str:
        if not snippets:
            return "(no codebase context retrieved)"
        return "\n".join(snippet.render() for snippet in snippets)

    def manifest(self) -> dict[str, Any]:
        return {
            "context_api_version": CONTEXT_API_VERSION,
            "active_provider": self.active.name if self.active else None,
            "probes": [probe.as_dict() for probe in self.probes],
            "caps": {
                "max_snippets": MAX_SNIPPETS,
                "max_snippet_chars": MAX_SNIPPET_CHARS,
                "max_total_chars": MAX_TOTAL_CHARS,
            },
        }


class StaticContext:
    """A frozen context set, used by tests and by task fixtures.

    Deterministic context is what makes a scoring regression attributable: with
    retrieval pinned, a score change can only have come from the prompt.
    """

    def __init__(self, snippets: dict[str, list[Snippet]] | None = None) -> None:
        self._snippets = snippets or {}
        self.active = None
        self.probes: list[ProbeResult] = []

    def resolve(self) -> None:
        return None

    def retrieve(self, query: str, limit: int = 12) -> list[Snippet]:
        return self._snippets.get(query, [])[:limit]

    def render(self, snippets: list[Snippet]) -> str:
        if not snippets:
            return "(no codebase context retrieved)"
        return "\n".join(snippet.render() for snippet in snippets)

    def manifest(self) -> dict[str, Any]:
        return {"context_api_version": CONTEXT_API_VERSION, "active_provider": "static"}
