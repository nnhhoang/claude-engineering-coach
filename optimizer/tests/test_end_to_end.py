"""The real GEPA engine, driven by deterministic offline models.

These tests run `gepa.optimize()` for real — the engine, the Pareto selection,
the reflective mutation proposer, our adapter. Only the two models are fakes,
and they are fakes with a property that makes the test meaningful: the task
model answers *better when the instruction asks for more*, so a score
improvement can only come from the prompt actually changing for the better.

Without this test the integration could be wired backwards and every unit test
would still pass.
"""

from __future__ import annotations

import json
from pathlib import Path

import gepa
import pytest

from coach_gepa.adapter import CoachPromptAdapter
from coach_gepa.budget import BudgetExceeded, CostGovernor
from coach_gepa.context import Snippet, StaticContext

SEED_INSTRUCTION = "Summarize the user's anti-patterns and recommend changes."

IMPROVED_INSTRUCTION = (
    "Summarize the user's anti-patterns and recommend changes.\n"
    "Cite the file path from the provided context for every claim.\n"
    "Include the exact number that triggered each recommendation."
)


class FakeTaskLM:
    """Answers in proportion to what the instruction asks for.

    This is the crux of the test: quality is a deterministic function of the
    candidate prompt, so GEPA improving the score proves GEPA improved the
    prompt.
    """

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, prompt) -> str:
        self.calls += 1
        text = str(prompt)
        instruction = text.split("--- CODEBASE CONTEXT")[0].lower()
        context_block = text.split("--- CODEBASE CONTEXT")[-1].split("--- SESSION DATA")[0]

        paths = []
        for line in context_block.splitlines():
            head = line.split(":")[0].strip()
            if "/" in head and "." in head and head not in paths:
                paths.append(head)

        heading = "## Recommendations" if "recommend" in instruction else "Some thoughts"
        item = "1. Reduce context thrash"
        if "cite" in instruction and paths:
            item += f" (see {paths[0]})"
        if "number" in instruction or "figure" in instruction:
            item += " — 31 events"
        return f"{heading}\n{item}\n"


class FakeReflectionLM:
    """Returns the improved instruction in the ``` block the proposer parses."""

    def __init__(self) -> None:
        self.calls = 0
        self.last_prompt = ""

    def __call__(self, prompt) -> str:
        self.calls += 1
        self.last_prompt = str(prompt)
        return f"```\n{IMPROVED_INSTRUCTION}\n```"


CONTEXT = StaticContext(
    {
        "thrash": [
            Snippet("core/detector-registry.ts", 12, "export function buildRegistry(", "static"),
            Snippet("mcp/analyzer-cache.ts", 8, "let cached: Analyzer | null = null", "static"),
        ]
    }
)


def make_tasks() -> list[dict]:
    return [
        {
            "id": f"t{index}",
            "component": "improve",
            "request": "produce the improvement list",
            "session_data": "sessions=48 thrash=31",
            "context_query": "thrash",
            "required_sections": ["recommend"],
            "requires_citation": True,
            "requires_evidence": True,
            "max_words": 120,
            "forbidden_phrases": ["best practice"],
        }
        for index in range(4)
    ]


def run_optimize(tmp_path: Path, *, seed: int = 0, max_metric_calls: int = 40, task_lm=None):
    tasks = make_tasks()
    adapter = CoachPromptAdapter(
        task_lm or FakeTaskLM(), CONTEXT, trace_path=tmp_path / "trace.jsonl"
    )
    return gepa.optimize(
        seed_candidate={"improve": SEED_INSTRUCTION},
        trainset=tasks[:2],
        valset=tasks[2:],
        adapter=adapter,
        reflection_lm=FakeReflectionLM(),
        max_metric_calls=max_metric_calls,
        reflection_minibatch_size=2,
        display_progress_bar=False,
        seed=seed,
        raise_on_exception=True,
        run_dir=str(tmp_path / "gepa"),
    )


@pytest.mark.slow
def test_gepa_improves_the_prompt_end_to_end(tmp_path: Path):
    result = run_optimize(tmp_path)

    best = result.best_candidate["improve"]
    assert best != SEED_INSTRUCTION, "the optimizer should have moved off the seed"
    assert "cite" in best.lower()

    scores = list(result.val_aggregate_scores)
    assert scores[result.best_idx] > scores[0], "the best candidate must beat the seed"
    assert scores[result.best_idx] == pytest.approx(1.0)


@pytest.mark.slow
def test_the_same_seed_produces_the_same_result(tmp_path: Path):
    """Reproducibility is what makes an unpredictable system debuggable: a
    score that moves between runs cannot be attributed to a prompt change."""
    first = run_optimize(tmp_path / "a", seed=0)
    second = run_optimize(tmp_path / "b", seed=0)
    assert first.best_candidate == second.best_candidate
    assert list(first.val_aggregate_scores) == list(second.val_aggregate_scores)


@pytest.mark.slow
def test_the_trace_explains_every_evaluation(tmp_path: Path):
    run_optimize(tmp_path)
    records = [
        json.loads(line)
        for line in (tmp_path / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    evaluations = [r for r in records if r["kind"] == "evaluate"]
    assert evaluations, "a run with no trace is a run that cannot be debugged"
    assert all("prompt" in r and "output" in r and "checks" in r for r in evaluations)
    assert any(r["kind"] == "reflective_dataset" for r in records)


@pytest.mark.slow
def test_budget_ceiling_stops_a_runaway_run(tmp_path: Path):
    """The ceiling must bind against the real engine, not just in isolation."""
    governed = CostGovernor(
        FakeTaskLM(), model="claude-opus-5", max_cost_usd=100.0, max_calls=5, label="task-lm"
    )
    with pytest.raises(BudgetExceeded, match="call ceiling"):
        run_optimize(tmp_path, max_metric_calls=1000, task_lm=governed)
    assert governed.usage.calls == 5


@pytest.mark.slow
def test_metric_call_ceiling_is_respected(tmp_path: Path):
    task_lm = FakeTaskLM()
    run_optimize(tmp_path, max_metric_calls=20, task_lm=task_lm)
    # GEPA counts a metric call per example evaluated; the engine must not run
    # away past the ceiling it was given.
    assert task_lm.calls <= 25, f"expected the ceiling to bind, saw {task_lm.calls} calls"


@pytest.mark.slow
def test_reflection_sees_the_actionable_feedback(tmp_path: Path):
    """GEPA's whole premise: the reflector reads *why* an answer failed, not a
    scalar. If the feedback never reaches it, the integration is pointless."""
    tasks = make_tasks()
    reflection = FakeReflectionLM()
    adapter = CoachPromptAdapter(FakeTaskLM(), CONTEXT)
    gepa.optimize(
        seed_candidate={"improve": SEED_INSTRUCTION},
        trainset=tasks[:2],
        valset=tasks[2:],
        adapter=adapter,
        reflection_lm=reflection,
        max_metric_calls=20,
        reflection_minibatch_size=2,
        display_progress_bar=False,
        seed=0,
        raise_on_exception=True,
        run_dir=str(tmp_path / "gepa"),
    )
    assert reflection.calls > 0, "the reflection model was never consulted"
    assert "grounded_paths" in reflection.last_prompt or "evidence" in reflection.last_prompt
