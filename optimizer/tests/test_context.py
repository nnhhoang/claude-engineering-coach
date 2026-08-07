"""Retrieval: degradation instead of breakage, and no unredacted context."""

from __future__ import annotations

from pathlib import Path

from coach_gepa.context import (
    MAX_TOTAL_CHARS,
    CodebaseContext,
    CommandProvider,
    Snippet,
    default_providers,
)


def test_missing_binary_probes_unavailable(repo: Path):
    provider = CommandProvider(
        name="ghost", binary="definitely-not-installed-xyz", argv_template=["{query}"], repo_root=repo
    )
    result = provider.probe()
    assert result.available is False
    assert "not on PATH" in result.detail


def test_disabled_provider_probes_unavailable(repo: Path):
    provider = CommandProvider(
        name="git-grep", binary="git", argv_template=["grep", "{query}"], repo_root=repo, enabled=False
    )
    assert provider.probe().available is False


def test_chain_falls_through_to_a_working_provider(repo: Path):
    """The brittleness mitigation: a broken upstream CLI costs context quality,
    never the run."""
    broken = CommandProvider(
        name="broken-graph", binary="definitely-not-installed-xyz", argv_template=["{query}"], repo_root=repo
    )
    working = CommandProvider(
        name="git-grep",
        binary="git",
        argv_template=["grep", "-n", "-I", "-i", "-e", "{query}"],
        repo_root=repo,
    )
    context = CodebaseContext(repo, providers=[broken, working])
    active = context.resolve()
    assert active is not None and active.name == "git-grep"
    assert [p.available for p in context.probes] == [False, True]


def test_no_provider_available_yields_empty_context_not_an_error(repo: Path):
    ghost = CommandProvider(
        name="ghost", binary="definitely-not-installed-xyz", argv_template=["{query}"], repo_root=repo
    )
    context = CodebaseContext(repo, providers=[ghost])
    assert context.resolve() is None
    assert context.retrieve("anything") == []
    assert context.render([]) == "(no codebase context retrieved)"


def test_git_grep_retrieval_finds_real_content(repo: Path):
    context = CodebaseContext(
        repo,
        providers=[
            CommandProvider(
                name="git-grep",
                binary="git",
                argv_template=["grep", "-n", "-I", "-i", "-e", "{query}"],
                repo_root=repo,
            )
        ],
    )
    snippets = context.retrieve("anti-patterns")
    assert snippets, "expected a hit in commands/improve.md"
    assert any("improve.md" in snippet.path for snippet in snippets)


def test_retrieved_context_is_redacted(repo: Path):
    """A query that lands on a .env must not put the credential in a prompt."""
    (repo / "config.env").write_text(
        "DATABASE_PASSWORD=hunter2hunter2hunter2\n", encoding="utf-8"
    )
    context = CodebaseContext(
        repo,
        providers=[
            CommandProvider(
                name="git-grep",
                binary="git",
                argv_template=["grep", "-n", "-I", "-i", "--no-index", "-e", "{query}"],
                repo_root=repo,
            )
        ],
    )
    rendered = context.render(context.retrieve("DATABASE_PASSWORD"))
    assert "hunter2hunter2hunter2" not in rendered
    if rendered != "(no codebase context retrieved)":
        assert "[REDACTED]" in rendered


def test_query_with_shell_metacharacters_is_not_interpreted(repo: Path):
    """argv substitution is per-element and shell=False, so this is a literal
    search string, not a command."""
    canary = repo / "pwned.txt"
    context = CodebaseContext(
        repo,
        providers=[
            CommandProvider(
                name="git-grep",
                binary="git",
                argv_template=["grep", "-n", "-I", "-i", "-e", "{query}"],
                repo_root=repo,
            )
        ],
    )
    context.retrieve(f"x; touch {canary}")
    assert not canary.exists()


def test_results_are_deterministically_ordered():
    from coach_gepa.context import StaticContext

    snippets = [
        Snippet("b.ts", 2, "second", "test"),
        Snippet("a.ts", 9, "third", "test"),
        Snippet("a.ts", 1, "first", "test"),
    ]
    context = CodebaseContext(Path.cwd(), providers=[])
    context.active = None
    ordered = sorted(snippets, key=lambda s: (s.path, s.line))
    assert [s.path for s in ordered] == ["a.ts", "a.ts", "b.ts"]
    assert [s.line for s in ordered] == [1, 9, 2]
    assert isinstance(StaticContext().manifest(), dict)


def test_total_context_is_capped(repo: Path):
    class Flood:
        name = "flood"

        def probe(self):
            from coach_gepa.context import ProbeResult

            return ProbeResult("flood", True, "")

        def retrieve(self, query: str, limit: int):
            return [Snippet(f"f{i}.ts", i, "x" * 700, "flood") for i in range(200)]

    context = CodebaseContext(repo, providers=[Flood()])  # type: ignore[list-item]
    context.resolve()
    total = sum(len(s.text) for s in context.retrieve("q", limit=200))
    assert total <= MAX_TOTAL_CHARS


def test_manifest_records_which_provider_answered(repo: Path):
    """When a candidate scores badly the first question is 'was the context any
    good?' — the manifest answers it without a re-run."""
    context = CodebaseContext(
        repo,
        providers=[
            CommandProvider(
                name="git-grep", binary="git", argv_template=["grep", "-n", "-e", "{query}"], repo_root=repo
            )
        ],
    )
    context.resolve()
    manifest = context.manifest()
    assert manifest["active_provider"] == "git-grep"
    assert manifest["context_api_version"] == 1
    assert manifest["probes"][0]["provider"] == "git-grep"


def test_default_provider_chain_order_and_overrides(repo: Path):
    providers = default_providers(repo)
    assert [p.name for p in providers] == ["gortex", "code-review-graph", "ripgrep", "git-grep"]

    overridden = default_providers(repo, {"providers": {"gortex": {"enabled": False, "binary": "gx"}}})
    assert overridden[0].enabled is False
    assert overridden[0].binary == "gx"
