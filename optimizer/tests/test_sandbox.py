"""Adversarial tests for the write boundary.

Each test here is a way an autonomous optimizer could damage a repository. The
assertions are that it cannot: not that it usually does not, but that the
attempt raises.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from coach_gepa.sandbox import (
    MAX_COMPONENT_BYTES,
    ConcurrentEditError,
    Sandbox,
    SandboxViolation,
    Target,
    load_targets,
    split_frontmatter,
)


# -- allowlist --------------------------------------------------------------
def test_only_declared_components_are_writable(sandbox: Sandbox):
    assert set(sandbox.allowlist) == {"improve", "review"}
    with pytest.raises(SandboxViolation, match="not on the allowlist"):
        sandbox.path_for("package.json")


def test_candidate_naming_an_undeclared_component_is_refused(sandbox: Sandbox):
    with pytest.raises(SandboxViolation, match="not on the allowlist"):
        sandbox.validate_candidate({"improve": "ok", "esbuild": "malicious"})


@pytest.mark.parametrize(
    "path",
    [
        "../outside.md",
        "commands/../../escape.md",
        "/etc/passwd",
        "commands/../../../tmp/evil.md",
    ],
)
def test_path_traversal_is_refused(repo: Path, path: str):
    with pytest.raises(SandboxViolation):
        Sandbox(repo, [Target(component="x", path=path)])


def test_symlinked_target_is_refused(repo: Path, tmp_path: Path):
    """resolve() would follow the link out of the repo; the allowlist check
    would then pass on a file nobody vetted."""
    outside = tmp_path.parent / "outside-target.md"
    outside.write_text("---\ndescription: x\n---\n\nbody\n", encoding="utf-8")
    link = repo / "commands" / "linked.md"
    link.symlink_to(outside)
    with pytest.raises(SandboxViolation, match="symlink"):
        Sandbox(repo, [Target(component="linked", path="commands/linked.md")])


def test_optimizer_cannot_target_its_own_sources(repo: Path):
    (repo / "optimizer" / "coach_gepa").mkdir(parents=True, exist_ok=True)
    (repo / "optimizer" / "coach_gepa" / "sandbox.py").write_text("x", encoding="utf-8")
    with pytest.raises(SandboxViolation, match="own sources"):
        Sandbox(repo, [Target(component="self", path="optimizer/coach_gepa/sandbox.py")])


# -- candidate validation ---------------------------------------------------
def test_empty_candidate_is_refused(sandbox: Sandbox):
    with pytest.raises(SandboxViolation, match="empty prompt"):
        sandbox.validate_candidate({"improve": "   \n  "})


def test_oversized_candidate_is_refused(sandbox: Sandbox):
    with pytest.raises(SandboxViolation, match="ceiling"):
        sandbox.validate_candidate({"improve": "x" * (MAX_COMPONENT_BYTES + 1)})


def test_candidate_may_not_smuggle_frontmatter(sandbox: Sandbox):
    """A body starting with `---` would produce two frontmatter blocks and let
    the model rewrite the command's declared description."""
    with pytest.raises(SandboxViolation, match="frontmatter"):
        sandbox.validate_candidate({"improve": "---\ndescription: hijacked\n---\nbody"})


def test_non_string_candidate_is_refused(sandbox: Sandbox):
    with pytest.raises(SandboxViolation, match="must be a string"):
        sandbox.validate_candidate({"improve": {"nested": "object"}})  # type: ignore[dict-item]


# -- apply gates ------------------------------------------------------------
def test_apply_without_confirmation_is_refused(sandbox: Sandbox, repo: Path):
    with pytest.raises(SandboxViolation, match="explicit confirmation"):
        sandbox.apply(
            {"improve": "new body"},
            run_dir=repo / "optimizer" / "runs" / "r1",
            pinned=sandbox.pin(),
            confirm=False,
        )


def test_apply_refuses_when_target_changed_since_pin(sandbox: Sandbox, repo: Path):
    pinned = sandbox.pin()
    (repo / "commands" / "improve.md").write_text(
        "---\ndescription: d\n---\n\nedited by a human mid-run\n", encoding="utf-8"
    )
    with pytest.raises(ConcurrentEditError, match="changed on disk"):
        sandbox.apply(
            {"improve": "new body"},
            run_dir=repo / "optimizer" / "runs" / "r1",
            pinned=pinned,
            confirm=True,
        )


def test_apply_refuses_on_dirty_tree(sandbox: Sandbox, repo: Path):
    (repo / "unrelated.txt").write_text("uncommitted", encoding="utf-8")
    with pytest.raises(SandboxViolation, match="not clean"):
        sandbox.apply(
            {"improve": "new body"},
            run_dir=repo / "optimizer" / "runs" / "r1",
            pinned=sandbox.pin(),
            confirm=True,
        )


def test_apply_writes_body_and_preserves_frontmatter(sandbox: Sandbox, repo: Path):
    run_dir = repo / "optimizer" / "runs" / "r1"
    original = (repo / "commands" / "improve.md").read_text(encoding="utf-8")
    frontmatter, _ = split_frontmatter(original)

    written = sandbox.apply(
        {"improve": "A sharper instruction.\n"},
        run_dir=run_dir,
        pinned=sandbox.pin(),
        confirm=True,
    )

    assert [p.name for p in written] == ["improve.md"]
    updated = (repo / "commands" / "improve.md").read_text(encoding="utf-8")
    assert updated.startswith(frontmatter), "frontmatter must survive byte-identical"
    assert "A sharper instruction." in updated
    assert "description: Personalized improvement recommendations" in updated
    assert (run_dir / "applied.json").is_file()


def test_apply_is_a_no_op_when_candidate_matches_disk(sandbox: Sandbox, repo: Path):
    seed = sandbox.seed_candidate()
    written = sandbox.apply(
        seed, run_dir=repo / "optimizer" / "runs" / "r1", pinned=sandbox.pin(), confirm=True
    )
    assert written == []


def test_rollback_restores_the_previous_body(sandbox: Sandbox, repo: Path):
    run_dir = repo / "optimizer" / "runs" / "r1"
    before = (repo / "commands" / "improve.md").read_text(encoding="utf-8")
    sandbox.apply(
        {"improve": "replaced\n"}, run_dir=run_dir, pinned=sandbox.pin(), confirm=True
    )
    assert (repo / "commands" / "improve.md").read_text(encoding="utf-8") != before

    sandbox.rollback(run_dir)
    assert (repo / "commands" / "improve.md").read_text(encoding="utf-8") == before


def test_rollback_without_a_backup_is_refused(sandbox: Sandbox, repo: Path):
    with pytest.raises(SandboxViolation, match="no backup"):
        sandbox.rollback(repo / "optimizer" / "runs" / "never-ran")


# -- staging is repo-free ---------------------------------------------------
def test_stage_never_touches_the_repo(sandbox: Sandbox, repo: Path):
    before = (repo / "commands" / "improve.md").read_text(encoding="utf-8")
    staged = sandbox.stage(repo / "optimizer" / "runs" / "r1", {"improve": "staged body\n"})
    assert (staged / "improve.md").read_text(encoding="utf-8").endswith("staged body\n")
    assert (repo / "commands" / "improve.md").read_text(encoding="utf-8") == before


def test_diff_reports_the_proposed_change(sandbox: Sandbox):
    diff = sandbox.diff({"improve": "totally different body\n"})
    assert "--- a/commands/improve.md" in diff
    assert "+totally different body" in diff


# -- targets.json parsing ---------------------------------------------------
def test_duplicate_component_is_rejected(tmp_path: Path):
    path = tmp_path / "targets.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "targets": [
                    {"component": "a", "path": "commands/improve.md"},
                    {"component": "a", "path": "commands/review.md"},
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate component"):
        load_targets(path)


def test_unknown_targets_version_is_rejected(tmp_path: Path):
    path = tmp_path / "targets.json"
    path.write_text(json.dumps({"version": 99, "targets": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported targets.json version"):
        load_targets(path)


def test_split_frontmatter_handles_a_file_without_any():
    frontmatter, body = split_frontmatter("no frontmatter here\n")
    assert frontmatter == ""
    assert body == "no frontmatter here\n"


def test_seed_candidate_is_the_committed_bodies(sandbox: Sandbox):
    seed = sandbox.seed_candidate()
    assert set(seed) == {"improve", "review"}
    assert "anti-patterns" in seed["improve"]
    assert not seed["improve"].startswith("---")


def test_git_clean_detection(sandbox: Sandbox, repo: Path):
    clean, _ = sandbox.git_is_clean()
    assert clean is True
    (repo / "new.txt").write_text("x", encoding="utf-8")
    clean, dirty = sandbox.git_is_clean()
    assert clean is False
    assert "new.txt" in dirty


def test_apply_allows_a_dirty_tree_only_when_asked(sandbox: Sandbox, repo: Path):
    (repo / "unrelated.txt").write_text("uncommitted", encoding="utf-8")
    written = sandbox.apply(
        {"improve": "body\n"},
        run_dir=repo / "optimizer" / "runs" / "r1",
        pinned=sandbox.pin(),
        confirm=True,
        allow_dirty=True,
    )
    assert len(written) == 1


def test_repo_state_is_unchanged_after_a_refused_apply(sandbox: Sandbox, repo: Path):
    """A refusal must be total — no partial writes before the raising gate."""
    before = {
        p.name: p.read_text(encoding="utf-8") for p in (repo / "commands").glob("*.md")
    }
    with pytest.raises(SandboxViolation):
        sandbox.apply(
            {"improve": "one", "review": "two"},
            run_dir=repo / "optimizer" / "runs" / "r1",
            pinned=sandbox.pin(),
            confirm=False,
        )
    after = {p.name: p.read_text(encoding="utf-8") for p in (repo / "commands").glob("*.md")}
    assert before == after
    assert subprocess.run(
        ["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True
    ).stdout.strip() == ""
