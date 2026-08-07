"""The operator surface, including the gates that make it safe to run.

The load-bearing assertion in this file is `test_optimize_never_touches_the_repo`:
optimization and application are two commands, and no flag fuses them.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from coach_gepa.cli import main

TASKS = [
    {
        "id": f"t{i}",
        "component": "improve",
        "request": "produce the improvement list",
        "session_data": "sessions=48 thrash=31",
        "context_query": "anti-patterns",
        "required_sections": ["recommend"],
        "requires_citation": False,
        "requires_evidence": True,
        "max_words": 150,
        "forbidden_phrases": ["best practice"],
    }
    for i in range(4)
]


@pytest.fixture
def cli_repo(repo: Path) -> Path:
    tasks_dir = repo / "optimizer" / "tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)
    (tasks_dir / "coaching.jsonl").write_text(
        "\n".join(json.dumps(task) for task in TASKS) + "\n", encoding="utf-8"
    )
    # Keep only the component the task suite exercises.
    (repo / "optimizer" / "targets.json").write_text(
        json.dumps(
            {"version": 1, "targets": [{"component": "improve", "path": "commands/improve.md"}]}
        ),
        encoding="utf-8",
    )
    # Run output must be ignored, or `optimize` dirties the tree and the
    # subsequent `apply` refuses — mirrors the real repo's .gitignore.
    (repo / ".gitignore").write_text("optimizer/runs/\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "fixtures"],
        cwd=repo,
        check=True,
    )
    return repo


def run(cli_repo: Path, *args: str) -> int:
    return main(["--repo-root", str(cli_repo), *args])


def test_doctor_reports_the_environment(cli_repo: Path, capsys):
    assert run(cli_repo, "doctor") == 0
    out = capsys.readouterr().out
    assert "gepa:" in out
    assert "targets:" in out
    assert "context provider:" in out
    assert "kill switch: not engaged" in out


def test_estimate_calls_no_model(cli_repo: Path, capsys):
    assert run(cli_repo, "estimate", "--max-metric-calls", "60") == 0
    out = capsys.readouterr().out
    assert "TOTAL" in out
    assert "no model was called" in out


def test_kill_switch_via_env(cli_repo: Path, monkeypatch):
    monkeypatch.setenv("COACH_GEPA_DISABLE", "1")
    assert run(cli_repo, "optimize", "--dry-run") == 2


def test_kill_switch_via_marker_file(cli_repo: Path):
    (cli_repo / "optimizer" / "DISABLED").write_text("halt", encoding="utf-8")
    assert run(cli_repo, "optimize", "--dry-run") == 2


def test_optimize_never_touches_the_repo(cli_repo: Path):
    """Optimization proposes into a run directory; only `apply` writes."""
    before = (cli_repo / "commands" / "improve.md").read_text(encoding="utf-8")
    assert run(cli_repo, "optimize", "--dry-run", "--run-id", "r1", "--max-metric-calls", "12") == 0
    assert (cli_repo / "commands" / "improve.md").read_text(encoding="utf-8") == before

    run_dir = cli_repo / "optimizer" / "runs" / "r1"
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] in {"completed", "stopped_on_budget"}
    assert manifest["dry_run"] is True
    assert (run_dir / "best.json").is_file()
    assert (run_dir / "staged" / "improve.md").is_file()


def test_manifest_records_provenance_for_debugging(cli_repo: Path):
    run(cli_repo, "optimize", "--dry-run", "--run-id", "r1", "--max-metric-calls", "12")
    manifest = json.loads(
        (cli_repo / "optimizer" / "runs" / "r1" / "manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["seed"] == 0
    assert manifest["gepa_pin"]
    assert manifest["context"]["context_api_version"] == 1
    assert "pinned_hashes" in manifest
    assert "usage" in manifest and "task_lm" in manifest["usage"]


def test_apply_requires_explicit_confirmation(cli_repo: Path):
    run(cli_repo, "optimize", "--dry-run", "--run-id", "r1", "--max-metric-calls", "12")
    before = (cli_repo / "commands" / "improve.md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit, match="explicit confirmation"):
        run(cli_repo, "apply", "--run", "r1")
    assert (cli_repo / "commands" / "improve.md").read_text(encoding="utf-8") == before


def test_apply_then_rollback_round_trips(cli_repo: Path, capsys):
    run(cli_repo, "optimize", "--dry-run", "--run-id", "r1", "--max-metric-calls", "12")
    before = (cli_repo / "commands" / "improve.md").read_text(encoding="utf-8")

    # Force a change so apply has something to write.
    best_path = cli_repo / "optimizer" / "runs" / "r1" / "best.json"
    best_path.write_text(json.dumps({"improve": "An optimized instruction.\n"}), encoding="utf-8")

    assert run(cli_repo, "apply", "--run", "r1", "--yes") == 0
    after = (cli_repo / "commands" / "improve.md").read_text(encoding="utf-8")
    assert "An optimized instruction." in after
    assert after.startswith("---"), "frontmatter must survive"

    assert run(cli_repo, "rollback", "--run", "r1") == 0
    assert (cli_repo / "commands" / "improve.md").read_text(encoding="utf-8") == before


def test_diff_shows_the_proposed_change(cli_repo: Path, capsys):
    run(cli_repo, "optimize", "--dry-run", "--run-id", "r1", "--max-metric-calls", "12")
    best_path = cli_repo / "optimizer" / "runs" / "r1" / "best.json"
    best_path.write_text(json.dumps({"improve": "Something else entirely.\n"}), encoding="utf-8")

    assert run(cli_repo, "diff", "--run", "r1") == 0
    out = capsys.readouterr().out
    assert "+Something else entirely." in out


def test_tasks_referencing_an_undeclared_component_are_rejected(cli_repo: Path):
    tasks = cli_repo / "optimizer" / "tasks" / "coaching.jsonl"
    tasks.write_text(
        json.dumps({"id": "x", "component": "not-declared", "request": "r"}) + "\n", encoding="utf-8"
    )
    with pytest.raises(SystemExit, match="undeclared components"):
        run(cli_repo, "optimize", "--dry-run")


def test_a_live_run_without_a_model_refuses_rather_than_spends(cli_repo: Path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert run(cli_repo, "optimize", "--task-model", "claude-haiku-4-5") == 1


def test_unknown_run_id_is_a_clear_error(cli_repo: Path):
    with pytest.raises(SystemExit, match="no such run"):
        run(cli_repo, "apply", "--run", "does-not-exist", "--yes")
