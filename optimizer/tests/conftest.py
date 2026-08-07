"""Shared fixtures.

Every test runs against a throwaway repository in `tmp_path`, never the real
one: a bug in the sandbox must not be able to damage the working tree of the
project it is meant to protect.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coach_gepa.context import Snippet, StaticContext  # noqa: E402
from coach_gepa.sandbox import Sandbox, load_targets  # noqa: E402

IMPROVE_MD = """---
description: Personalized improvement recommendations
argument-hint: "[from YYYY-MM-DD] [to YYYY-MM-DD]"
---

Summarize the user's anti-patterns and recommend changes.
"""

REVIEW_MD = """---
description: Blast-radius code review
argument-hint: "[base ref]"
---

Review the impact slice reported by the graph.
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A minimal git repo with the two optimizable command files."""
    (tmp_path / "commands").mkdir()
    (tmp_path / "commands" / "improve.md").write_text(IMPROVE_MD, encoding="utf-8")
    (tmp_path / "commands" / "review.md").write_text(REVIEW_MD, encoding="utf-8")
    (tmp_path / "optimizer").mkdir()
    (tmp_path / "optimizer" / "targets.json").write_text(
        json.dumps(
            {
                "version": 1,
                "targets": [
                    {"component": "improve", "path": "commands/improve.md"},
                    {"component": "review", "path": "commands/review.md"},
                ],
            }
        ),
        encoding="utf-8",
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"],
        cwd=tmp_path,
        check=True,
    )
    return tmp_path


@pytest.fixture
def targets(repo: Path):
    return load_targets(repo / "optimizer" / "targets.json")


@pytest.fixture
def sandbox(repo: Path, targets) -> Sandbox:
    return Sandbox(repo, targets)


@pytest.fixture
def static_context() -> StaticContext:
    return StaticContext(
        {
            "redactSecrets": [
                Snippet("core/redact-secrets.ts", 42, "export function redactSecrets(", "static"),
                Snippet("test/redact-secrets.test.ts", 12, "const REDACTED = /..REDACTED/", "static"),
            ],
            "analyzer cache": [
                Snippet("mcp/analyzer-cache.ts", 8, "let cached: Analyzer | null = null", "static"),
            ],
        }
    )


@pytest.fixture
def task() -> dict:
    return {
        "id": "t1",
        "component": "improve",
        "request": "produce the list",
        "session_data": "sessions=10",
        "context_query": "redactSecrets",
        "required_sections": ["recommend"],
        "requires_citation": True,
        "requires_evidence": True,
        "max_words": 100,
        "forbidden_phrases": ["best practice"],
    }
