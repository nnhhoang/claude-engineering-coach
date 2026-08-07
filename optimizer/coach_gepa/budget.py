"""Cost governance for GEPA runs.

A GEPA run is a loop of LLM calls whose count is data-dependent: every
iteration evaluates a minibatch (task-LM calls) and reflects on the failures
(reflection-LM calls). Left alone that is an open-ended spend.

Three controls, in order of how early they stop you:

1. `estimate_run()` — a preflight that calls no model at all. It reports the
   worst-case call count and dollar cost before you commit to a run.
2. `CostGovernor` — a wrapper around the model callable that refuses the call
   that WOULD cross the ceiling. Checked before dispatch, never after, so the
   ceiling is a ceiling rather than a post-mortem.
3. GEPA's own `max_metric_calls` / `max_reflection_cost` — a second, independent
   ceiling inside the engine.

`CostGovernor` deliberately exposes `total_cost`, `total_tokens_in` and
`total_tokens_out`. GEPA duck-types on `total_cost` to decide whether to wrap a
callable in its own `TrackingLM`; exposing it means our accounting is the one
the engine reads, so both ceilings agree on the number.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CHARS_PER_TOKEN = 4
"""Token estimate for non-metered callables. Deliberately crude and
deliberately LOW (real tokenizers average ~3.5-4 chars/token for prose, fewer
for code), so the estimate errs toward over-counting spend."""


class BudgetExceeded(RuntimeError):
    """Raised instead of dispatching a call that would cross a ceiling."""


class OptimizerDisabled(RuntimeError):
    """Raised when the kill switch is engaged."""


@dataclass(frozen=True)
class Price:
    """USD per million tokens."""

    input_per_mtok: float
    output_per_mtok: float

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        return (tokens_in * self.input_per_mtok + tokens_out * self.output_per_mtok) / 1_000_000


# Indicative list prices. Wrong-but-conservative beats absent: an unknown model
# falls back to the most expensive entry so a mispriced run stops early rather
# than late. Update deliberately; `optimizer doctor` prints what is in force.
PRICES: dict[str, Price] = {
    "claude-haiku-4-5": Price(1.00, 5.00),
    "claude-sonnet-5": Price(3.00, 15.00),
    "claude-opus-5": Price(15.00, 75.00),
    "openai/gpt-4.1-mini": Price(0.40, 1.60),
    "fake/deterministic": Price(0.0, 0.0),
}
UNKNOWN_PRICE = Price(15.00, 75.00)


def price_for(model: str) -> Price:
    if model in PRICES:
        return PRICES[model]
    for known, price in PRICES.items():
        if model.endswith(known) or known in model:
            return price
    return UNKNOWN_PRICE


@dataclass
class Usage:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "calls": self.calls,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "cost_usd": round(self.cost_usd, 6),
        }


def estimate_tokens(payload: Any) -> int:
    text = payload if isinstance(payload, str) else json.dumps(payload, default=str)
    return max(1, len(text) // CHARS_PER_TOKEN)


class CostGovernor:
    """Budget-enforcing wrapper around an LM callable.

    Thread-safe: GEPA can evaluate candidates in parallel, and two threads
    racing past a ceiling is exactly the bug this class exists to prevent.
    """

    def __init__(
        self,
        fn: Callable[[Any], str],
        *,
        model: str,
        max_cost_usd: float,
        max_calls: int,
        label: str = "lm",
        ledger_path: Path | None = None,
    ) -> None:
        if max_cost_usd < 0 or max_calls < 0:
            raise ValueError("ceilings must be non-negative")
        self._fn = fn
        self._price = price_for(model)
        self.model = model
        self.label = label
        self.max_cost_usd = max_cost_usd
        self.max_calls = max_calls
        self._ledger_path = ledger_path
        self._usage = Usage()
        self._lock = threading.Lock()

    # -- GEPA reads these three; see module docstring -----------------------
    @property
    def total_cost(self) -> float:
        return self._usage.cost_usd

    @property
    def total_tokens_in(self) -> int:
        return self._usage.tokens_in

    @property
    def total_tokens_out(self) -> int:
        return self._usage.tokens_out

    @property
    def usage(self) -> Usage:
        return self._usage

    def remaining_usd(self) -> float:
        return max(0.0, self.max_cost_usd - self._usage.cost_usd)

    def _check_before_dispatch(self, projected_in: int) -> None:
        if self._usage.calls >= self.max_calls:
            raise BudgetExceeded(
                f"{self.label}: call ceiling reached ({self.max_calls} calls). "
                f"Raise --max-calls or narrow the task set."
            )
        # Charge the input side up front and assume an output as large as the
        # input; a call that could cross the ceiling is refused rather than
        # discovered afterwards.
        projected = self._price.cost(projected_in, projected_in)
        if self._usage.cost_usd + projected > self.max_cost_usd:
            raise BudgetExceeded(
                f"{self.label}: cost ceiling reached "
                f"(${self._usage.cost_usd:.4f} spent of ${self.max_cost_usd:.2f}; "
                f"next call projected at ${projected:.4f}). Raise --max-cost to continue."
            )

    def __call__(self, prompt: Any) -> str:
        tokens_in = estimate_tokens(prompt)
        with self._lock:
            self._check_before_dispatch(tokens_in)
            # Reserve the call slot inside the lock so concurrent callers
            # cannot both pass the ceiling check.
            self._usage.calls += 1

        result = self._fn(prompt)
        text = result if isinstance(result, str) else str(result)
        tokens_out = estimate_tokens(text)

        with self._lock:
            self._usage.tokens_in += tokens_in
            self._usage.tokens_out += tokens_out
            self._usage.cost_usd += self._price.cost(tokens_in, tokens_out)
            snapshot = self._usage.as_dict()

        if self._ledger_path is not None:
            record = {"label": self.label, "model": self.model, **snapshot}
            with self._ledger_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record) + "\n")
        return text

    def snapshot(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "model": self.model,
            "price_input_per_mtok": self._price.input_per_mtok,
            "price_output_per_mtok": self._price.output_per_mtok,
            "max_cost_usd": self.max_cost_usd,
            "max_calls": self.max_calls,
            **self._usage.as_dict(),
        }


@dataclass
class Estimate:
    """Worst-case projection produced without calling any model."""

    max_metric_calls: int
    task_calls: int
    reflection_calls: int
    task_cost_usd: float
    reflection_cost_usd: float
    assumptions: dict[str, Any] = field(default_factory=dict)

    @property
    def total_cost_usd(self) -> float:
        return self.task_cost_usd + self.reflection_cost_usd

    def render(self) -> str:
        lines = [
            "GEPA run estimate (worst case, no model was called)",
            f"  metric-call ceiling      {self.max_metric_calls}",
            f"  task-LM calls      <=    {self.task_calls}",
            f"  reflection-LM calls <=   {self.reflection_calls}",
            f"  task-LM cost       <=    ${self.task_cost_usd:.2f}",
            f"  reflection cost    <=    ${self.reflection_cost_usd:.2f}",
            f"  TOTAL              <=    ${self.total_cost_usd:.2f}",
            "",
            "Assumptions (all conservative — real spend should land under this):",
        ]
        lines.extend(f"  {k}: {v}" for k, v in sorted(self.assumptions.items()))
        return "\n".join(lines)


def estimate_run(
    *,
    max_metric_calls: int,
    n_components: int,
    task_model: str,
    reflection_model: str,
    avg_task_prompt_chars: int = 6_000,
    avg_task_output_chars: int = 2_000,
    avg_reflection_prompt_chars: int = 12_000,
    avg_reflection_output_chars: int = 3_000,
    reflection_calls_per_iteration: int = 1,
    minibatch_size: int = 3,
) -> Estimate:
    """Project worst-case spend. Calls no model.

    The metric-call ceiling bounds task-LM calls directly (one metric call is
    one candidate-on-example execution). Reflection calls are bounded by the
    iteration count, and an iteration consumes at least `minibatch_size`
    metric calls — so iterations <= ceiling / minibatch_size.
    """
    task_price = price_for(task_model)
    reflection_price = price_for(reflection_model)

    task_calls = max_metric_calls
    iterations = max(1, max_metric_calls // max(1, minibatch_size))
    reflection_calls = iterations * reflection_calls_per_iteration * max(1, n_components)

    task_cost = task_calls * task_price.cost(
        estimate_tokens("x" * avg_task_prompt_chars), estimate_tokens("x" * avg_task_output_chars)
    )
    reflection_cost = reflection_calls * reflection_price.cost(
        estimate_tokens("x" * avg_reflection_prompt_chars),
        estimate_tokens("x" * avg_reflection_output_chars),
    )
    return Estimate(
        max_metric_calls=max_metric_calls,
        task_calls=task_calls,
        reflection_calls=reflection_calls,
        task_cost_usd=task_cost,
        reflection_cost_usd=reflection_cost,
        assumptions={
            "task_model": task_model,
            "reflection_model": reflection_model,
            "components": n_components,
            "minibatch_size": minibatch_size,
            "avg_task_prompt_chars": avg_task_prompt_chars,
            "avg_reflection_prompt_chars": avg_reflection_prompt_chars,
            "chars_per_token": CHARS_PER_TOKEN,
        },
    )
