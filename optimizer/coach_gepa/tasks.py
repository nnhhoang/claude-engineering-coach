"""Task-suite loading and the train/val split.

The split is deterministic (sorted by id, then strided) rather than random:
GEPA reports validation scores as the headline number, and a split that moved
between runs would make two runs incomparable. Striding rather than slicing
keeps both halves representative when the suite is ordered by component.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"id", "component", "request"}


def load_tasks(path: Path) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    seen: set[str] = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        try:
            task = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
        missing = REQUIRED_KEYS - task.keys()
        if missing:
            raise ValueError(f"{path}:{lineno}: task is missing key(s) {sorted(missing)}")
        if task["id"] in seen:
            raise ValueError(f"{path}:{lineno}: duplicate task id {task['id']!r}")
        seen.add(task["id"])
        tasks.append(task)
    if not tasks:
        raise ValueError(f"{path}: task suite is empty")
    return tasks


def split_tasks(
    tasks: list[dict[str, Any]], val_fraction: float = 0.4
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic train/val split. Every task lands in exactly one side."""
    if not 0.0 < val_fraction < 1.0:
        raise ValueError("val_fraction must be strictly between 0 and 1")
    ordered = sorted(tasks, key=lambda task: str(task["id"]))
    stride = max(2, round(1 / val_fraction))
    val = [task for index, task in enumerate(ordered) if index % stride == 0]
    train = [task for index, task in enumerate(ordered) if index % stride != 0]
    if not train or not val:  # pragma: no cover - only with a 1-task suite
        return ordered, ordered
    return train, val


def components_used(tasks: list[dict[str, Any]]) -> set[str]:
    return {str(task["component"]) for task in tasks}
