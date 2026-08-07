"""Task-suite loading, validation, and the deterministic split."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach_gepa.tasks import components_used, load_tasks, split_tasks

REPO_SUITE = Path(__file__).resolve().parents[1] / "tasks" / "coaching.jsonl"


def write_suite(path: Path, tasks: list[dict]) -> Path:
    path.write_text("\n".join(json.dumps(task) for task in tasks) + "\n", encoding="utf-8")
    return path


def test_loads_the_committed_suite():
    tasks = load_tasks(REPO_SUITE)
    assert len(tasks) >= 10
    assert components_used(tasks) == {"improve", "review"}


def test_comment_lines_are_ignored(tmp_path: Path):
    path = tmp_path / "s.jsonl"
    path.write_text(
        '// a comment\n{"id":"a","component":"improve","request":"r"}\n\n', encoding="utf-8"
    )
    assert len(load_tasks(path)) == 1


def test_missing_required_key_is_rejected(tmp_path: Path):
    path = write_suite(tmp_path / "s.jsonl", [{"id": "a", "component": "improve"}])
    with pytest.raises(ValueError, match="missing key"):
        load_tasks(path)


def test_duplicate_id_is_rejected(tmp_path: Path):
    path = write_suite(
        tmp_path / "s.jsonl",
        [
            {"id": "a", "component": "improve", "request": "r"},
            {"id": "a", "component": "improve", "request": "r"},
        ],
    )
    with pytest.raises(ValueError, match="duplicate task id"):
        load_tasks(path)


def test_invalid_json_names_the_line(tmp_path: Path):
    path = tmp_path / "s.jsonl"
    path.write_text('{"id":"a"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="s.jsonl:1"):
        load_tasks(path)


def test_empty_suite_is_rejected(tmp_path: Path):
    path = tmp_path / "s.jsonl"
    path.write_text("// only comments\n", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_tasks(path)


def test_split_is_deterministic_and_disjoint():
    tasks = load_tasks(REPO_SUITE)
    first_train, first_val = split_tasks(tasks)
    second_train, second_val = split_tasks(list(reversed(tasks)))

    assert [t["id"] for t in first_train] == [t["id"] for t in second_train]
    assert [t["id"] for t in first_val] == [t["id"] for t in second_val]

    train_ids = {t["id"] for t in first_train}
    val_ids = {t["id"] for t in first_val}
    assert not train_ids & val_ids
    assert train_ids | val_ids == {t["id"] for t in tasks}


def test_split_rejects_a_degenerate_fraction():
    tasks = load_tasks(REPO_SUITE)
    for fraction in (0.0, 1.0, -0.5):
        with pytest.raises(ValueError):
            split_tasks(tasks, fraction)
