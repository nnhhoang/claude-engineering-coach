"""Adapter behaviour, especially the failure-containment contract."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach_gepa.adapter import CoachPromptAdapter


def constant_lm(_prompt):
    return "## Recommendations\n1. 31 events in core/redact-secrets.ts\n"


def test_evaluate_scores_every_example(static_context, task):
    adapter = CoachPromptAdapter(constant_lm, static_context)
    batch = adapter.evaluate([task, task], {"improve": "instruction"}, capture_traces=True)
    assert len(batch.scores) == 2
    assert len(batch.outputs) == 2
    assert batch.trajectories is not None and len(batch.trajectories) == 2
    assert all(0.0 <= score <= 1.0 for score in batch.scores)


def test_trajectories_are_omitted_unless_requested(static_context, task):
    adapter = CoachPromptAdapter(constant_lm, static_context)
    batch = adapter.evaluate([task], {"improve": "instruction"}, capture_traces=False)
    assert batch.trajectories is None


def test_a_failing_example_scores_zero_instead_of_raising(static_context, task):
    """GEPA's protocol is explicit: a per-example failure must not abort the
    iteration, or the information in the rest of the batch is lost."""

    def exploding_lm(_prompt):
        raise TimeoutError("model timed out")

    adapter = CoachPromptAdapter(exploding_lm, static_context)
    batch = adapter.evaluate([task], {"improve": "instruction"}, capture_traces=True)
    assert batch.scores == [0.0]
    assert batch.outputs == [""]
    assert "TimeoutError" in batch.trajectories[0]["error"]


def test_one_failure_does_not_poison_its_neighbours(static_context, task):
    calls = {"n": 0}

    def flaky_lm(_prompt):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transient")
        return "## Recommendations\n1. 31 events in core/redact-secrets.ts\n"

    adapter = CoachPromptAdapter(flaky_lm, static_context)
    batch = adapter.evaluate([task, task], {"improve": "i"}, capture_traces=True)
    assert batch.scores[0] == 0.0
    assert batch.scores[1] > 0.0


def test_missing_component_is_systemic_and_raises(static_context, task):
    """A candidate that does not describe the system under test is a wiring
    bug; scoring it would hide the defect."""
    adapter = CoachPromptAdapter(constant_lm, static_context)
    with pytest.raises(KeyError, match="absent from candidate"):
        adapter.evaluate([task], {"some-other-component": "text"})


def test_session_data_is_redacted_before_reaching_the_model(static_context, task):
    seen: list[str] = []

    def capturing_lm(prompt):
        seen.append(prompt)
        return "ok"

    leaky = {**task, "session_data": "note DATABASE_PASSWORD=hunter2hunter2hunter2"}
    CoachPromptAdapter(capturing_lm, static_context).evaluate([leaky], {"improve": "i"})
    assert "hunter2hunter2hunter2" not in seen[0]
    assert "[REDACTED]" in seen[0]


def test_reflective_dataset_contains_only_imperfect_examples(static_context, task):
    """A passing example carries no signal about what to change, and every
    record costs reflection tokens."""

    def weak_lm(_prompt):
        return "some prose with no headings, no citations and no figures"

    adapter = CoachPromptAdapter(weak_lm, static_context)
    # Same weak answer, but this task demands nothing of it — so it scores 1.0
    # while the strict task alongside it does not.
    undemanding = {
        **task,
        "requires_citation": False,
        "requires_evidence": False,
        "required_sections": [],
        "max_words": 0,
        "forbidden_phrases": [],
    }
    batch = adapter.evaluate([task, undemanding], {"improve": "i"}, capture_traces=True)
    assert batch.scores[0] < 1.0
    assert batch.scores[1] == 1.0

    dataset = adapter.make_reflective_dataset({"improve": "i"}, batch, ["improve"])
    assert len(dataset["improve"]) == 1, "only the imperfect example should appear"


def test_reflective_records_carry_the_feedback_the_proposer_reads(static_context, task):
    def weak_lm(_prompt):
        return "no sections, no citations, no numbers"

    adapter = CoachPromptAdapter(weak_lm, static_context)
    batch = adapter.evaluate([task], {"improve": "i"}, capture_traces=True)
    dataset = adapter.make_reflective_dataset({"improve": "i"}, batch, ["improve"])
    record = dataset["improve"][0]
    assert set(record) == {"Inputs", "Generated Outputs", "Feedback"}
    assert record["Feedback"].strip(), "the feedback is the entire point of GEPA"
    assert "[" in record["Feedback"], "feedback should name the failing check"


def test_reflective_dataset_ignores_components_not_requested(static_context, task):
    adapter = CoachPromptAdapter(constant_lm, static_context)
    batch = adapter.evaluate([task], {"improve": "i"}, capture_traces=True)
    dataset = adapter.make_reflective_dataset({"improve": "i"}, batch, ["review"])
    assert dataset == {"review": []}


def test_trace_records_what_the_model_actually_saw(static_context, task, tmp_path: Path):
    """Without this, a run whose retrieval silently returned nothing looks
    identical to one whose prompt is bad."""
    trace = tmp_path / "trace.jsonl"
    adapter = CoachPromptAdapter(constant_lm, static_context, trace_path=trace)
    adapter.evaluate([task], {"improve": "instruction"}, capture_traces=True)

    records = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
    assert records[0]["kind"] == "evaluate"
    assert "core/redact-secrets.ts" in records[0]["context"]
    assert records[0]["prompt"].startswith("instruction")
    assert "checks" in records[0]


def test_metric_calls_are_counted(static_context, task):
    adapter = CoachPromptAdapter(constant_lm, static_context)
    adapter.evaluate([task, task, task], {"improve": "i"})
    assert adapter.metric_calls == 3


def test_output_is_truncated_to_a_ceiling(static_context, task):
    adapter = CoachPromptAdapter(lambda _p: "x" * 10_000, static_context, max_output_chars=100)
    batch = adapter.evaluate([task], {"improve": "i"})
    assert len(batch.outputs[0]) == 100
