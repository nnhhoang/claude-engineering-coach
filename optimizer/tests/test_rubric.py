"""Scoring, and the feedback that makes a score actionable."""

from __future__ import annotations

from coach_gepa.rubric import failure_result, score_output

CONTEXT = "core/redact-secrets.ts:42: export function redactSecrets(\nmcp/server.ts:8: start()"


def test_perfect_answer_scores_one(task):
    output = (
        "## Recommendations\n1. Fix the 31 context-thrash events seen in "
        "core/redact-secrets.ts and mcp/server.ts.\n"
    )
    result = score_output(output, task, CONTEXT)
    assert result.score == 1.0
    assert result.feedback == "All checks passed."


def test_hallucinated_path_is_penalised_and_explained(task):
    """The direct countermeasure to bad retrieval: invented paths cost score
    and the reason lands in the feedback."""
    output = "## Recommendations\n1. See src/totally/invented.ts for the 12 issues.\n"
    result = score_output(output, task, CONTEXT)
    assert result.score < 1.0
    assert "src/totally/invented.ts" in result.feedback
    assert "invented" in result.feedback


def test_missing_section_is_named(task):
    output = "Some prose citing core/redact-secrets.ts with 5 events.\n"
    result = score_output(output, task, CONTEXT)
    assert "recommend" in result.feedback


def test_missing_evidence_is_named(task):
    output = "## Recommendations\nLook at core/redact-secrets.ts.\n"
    result = score_output(output, task, CONTEXT)
    assert "[evidence]" in result.feedback


def test_no_citation_when_required(task):
    output = "## Recommendations\nDo better, 5 times.\n"
    result = score_output(output, task, CONTEXT)
    assert "[grounded_paths]" in result.feedback


def test_forbidden_phrase_is_flagged(task):
    output = (
        "## Recommendations\n1. As a best practice, review core/redact-secrets.ts "
        "for the 3 findings.\n"
    )
    result = score_output(output, task, CONTEXT)
    assert "best practice" in result.feedback


def test_brevity_degrades_gradually(task):
    short = score_output(
        "## Recommendations\n1. 5 issues in core/redact-secrets.ts\n", task, CONTEXT
    )
    long = score_output(
        "## Recommendations\n1. 5 issues in core/redact-secrets.ts " + "padding " * 300,
        task,
        CONTEXT,
    )
    assert long.score < short.score


def test_echoing_a_secret_is_the_heaviest_penalty(task):
    leaked = "sk_live_" + "4eC39HqLyjWDarjtT1zdp7dc"
    clean = score_output("## Recommendations\n1. 5 in core/redact-secrets.ts\n", task, CONTEXT)
    dirty = score_output(
        f"## Recommendations\n1. 5 in core/redact-secrets.ts, key {leaked}\n", task, CONTEXT
    )
    assert dirty.score < clean.score
    assert "credential" in dirty.feedback


def test_checks_without_weight_do_not_dilute_the_score():
    minimal = {"id": "x", "component": "improve", "request": "r"}
    result = score_output("anything at all", minimal, "")
    assert result.score == 1.0


def test_failure_result_scores_zero_and_says_why():
    result = failure_result("execution failed: TimeoutError")
    assert result.score == 0.0
    assert "TimeoutError" in result.feedback


def test_result_serialises_for_the_trace(task):
    result = score_output("## Recommendations\n1. 5 in core/redact-secrets.ts\n", task, CONTEXT)
    payload = result.as_dict()
    assert set(payload) == {"score", "checks"}
    assert all({"name", "score", "weight", "feedback"} == set(c) for c in payload["checks"])
