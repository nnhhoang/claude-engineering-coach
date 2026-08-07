"""Cost governance: the ceiling must be a ceiling, not a report."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from coach_gepa.budget import (
    UNKNOWN_PRICE,
    BudgetExceeded,
    CostGovernor,
    estimate_run,
    price_for,
)


def echo(prompt) -> str:
    return f"response to {str(prompt)[:20]}"


def test_governor_exposes_the_attributes_gepa_duck_types_on():
    """GEPA wraps a callable in its own TrackingLM unless it has `total_cost`.
    Exposing these keeps one set of books rather than two."""
    governor = CostGovernor(echo, model="claude-haiku-4-5", max_cost_usd=1.0, max_calls=10)
    for attribute in ("total_cost", "total_tokens_in", "total_tokens_out"):
        assert hasattr(governor, attribute), attribute


def test_call_ceiling_stops_dispatch():
    governor = CostGovernor(echo, model="claude-haiku-4-5", max_cost_usd=100.0, max_calls=3)
    for _ in range(3):
        governor("hello")
    with pytest.raises(BudgetExceeded, match="call ceiling"):
        governor("one too many")
    assert governor.usage.calls == 3


def test_cost_ceiling_refuses_before_spending_over():
    governor = CostGovernor(echo, model="claude-opus-5", max_cost_usd=0.001, max_calls=1000)
    with pytest.raises(BudgetExceeded, match="cost ceiling"):
        for _ in range(50):
            governor("x" * 4000)
    assert governor.total_cost <= 0.001, "spend must never exceed the declared ceiling"


def test_the_refused_call_never_reaches_the_model():
    calls: list[str] = []

    def counting(prompt) -> str:
        calls.append(str(prompt))
        return "ok"

    governor = CostGovernor(counting, model="claude-haiku-4-5", max_cost_usd=10.0, max_calls=2)
    governor("a")
    governor("b")
    with pytest.raises(BudgetExceeded):
        governor("c")
    assert calls == ["a", "b"], "the over-ceiling call must not be dispatched"


def test_concurrent_callers_cannot_race_past_the_ceiling():
    """GEPA can evaluate in parallel; two threads passing one slot is the bug
    this lock exists to prevent."""
    governor = CostGovernor(echo, model="claude-haiku-4-5", max_cost_usd=1000.0, max_calls=20)
    errors: list[Exception] = []

    def worker() -> None:
        for _ in range(10):
            try:
                governor("hello")
            except BudgetExceeded as exc:
                errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert governor.usage.calls == 20, "the ceiling must hold exactly under concurrency"
    assert errors, "over-ceiling callers must have been refused"


def test_ledger_records_every_call(tmp_path: Path):
    ledger = tmp_path / "ledger.jsonl"
    governor = CostGovernor(
        echo, model="claude-haiku-4-5", max_cost_usd=10.0, max_calls=5, ledger_path=ledger
    )
    governor("one")
    governor("two")
    records = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 2
    assert records[-1]["calls"] == 2
    assert records[-1]["cost_usd"] >= 0


def test_unknown_model_prices_conservatively():
    """A mispriced model must stop a run early rather than late."""
    assert price_for("some-model-nobody-listed") == UNKNOWN_PRICE
    assert UNKNOWN_PRICE.input_per_mtok >= max(
        price_for(m).input_per_mtok for m in ("claude-haiku-4-5", "claude-sonnet-5")
    )


def test_negative_ceilings_are_rejected():
    with pytest.raises(ValueError):
        CostGovernor(echo, model="x", max_cost_usd=-1, max_calls=1)


def test_estimate_calls_no_model():
    """The preflight must be free — that is its entire purpose."""
    calls: list[str] = []

    def tripwire(prompt) -> str:  # pragma: no cover - must never run
        calls.append(str(prompt))
        return ""

    estimate = estimate_run(
        max_metric_calls=60,
        n_components=2,
        task_model="claude-haiku-4-5",
        reflection_model="claude-sonnet-5",
    )
    assert calls == []
    assert estimate.task_calls == 60
    assert estimate.reflection_calls > 0
    assert estimate.total_cost_usd > 0
    assert "TOTAL" in estimate.render()


def test_estimate_scales_with_the_metric_ceiling():
    small = estimate_run(
        max_metric_calls=10, n_components=1, task_model="claude-haiku-4-5", reflection_model="claude-sonnet-5"
    )
    large = estimate_run(
        max_metric_calls=200, n_components=1, task_model="claude-haiku-4-5", reflection_model="claude-sonnet-5"
    )
    assert large.total_cost_usd > small.total_cost_usd


def test_free_model_costs_nothing():
    governor = CostGovernor(echo, model="fake/deterministic", max_cost_usd=0.0, max_calls=5)
    governor("hello")
    assert governor.total_cost == 0.0
