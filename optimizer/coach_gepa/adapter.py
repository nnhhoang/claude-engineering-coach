"""The GEPA integration point for coach command prompts.

`CoachPromptAdapter` implements the two methods GEPA requires:

- `evaluate` runs a candidate prompt over a batch of coaching tasks and scores
  each answer with the rubric;
- `make_reflective_dataset` turns the failures into the input/output/feedback
  records the reflection model reads to propose a better prompt.

Contract details that are easy to get wrong, and are honoured here:

- **Never raise for a single example.** GEPA's adapter protocol is explicit:
  a per-example failure must come back as a low score with a trajectory that
  explains it, not an exception. An exception aborts the iteration and loses
  the information. Only systemic faults (a missing component in the candidate)
  propagate.
- **Scores are calibrated to [0, 1].** GEPA sums them for minibatch acceptance
  and averages them over the validation set; a metric with drifting scale
  would corrupt both.
- **Trajectories are opaque to GEPA** but must carry everything the reflective
  dataset needs, so each one holds the rendered input, the raw output, the
  per-check breakdown, and the retrieval provenance.

Every evaluation is appended to a JSONL trace. When a run ends badly the trace
is the answer to "what did the model actually see?" — without it, an agent
whose retrieval quietly returned nothing looks identical to one whose prompt
is bad.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from gepa.core.adapter import EvaluationBatch, GEPAAdapter

from .budget import BudgetExceeded, OptimizerDisabled
from .redact import redact
from .rubric import RubricResult, failure_result, score_output

SYSTEMIC_ERRORS = (BudgetExceeded, OptimizerDisabled)
"""Exceptions that must NEVER be contained as a per-example failure.

The adapter protocol says to swallow per-example errors and score them 0 — but
a budget ceiling is not a property of an example, it is a decision to stop. An
early version caught these along with everything else, and the observed
behaviour was the worst possible one: the ceiling refused every call, the
adapter scored each refusal 0.0, and GEPA cheerfully iterated 250 more times
on an all-zero landscape. Pinned by
`test_end_to_end.py::test_budget_ceiling_stops_a_runaway_run`."""

TASK_TEMPLATE = """{instruction}

--- CODEBASE CONTEXT (retrieved by: {provider}) ---
{context}

--- SESSION DATA ---
{session_data}

--- REQUEST ---
{request}
"""


class CoachPromptAdapter(GEPAAdapter):
    def __init__(
        self,
        task_lm: Callable[[str], str],
        context: Any,
        *,
        trace_path: Path | None = None,
        max_output_chars: int = 20_000,
    ) -> None:
        self.task_lm = task_lm
        self.context = context
        self.trace_path = trace_path
        self.max_output_chars = max_output_chars
        self.metric_calls = 0

    # -- helpers ------------------------------------------------------------
    def _retrieve(self, task: dict[str, Any]) -> tuple[str, str]:
        query = task.get("context_query", "")
        if not query:
            return "(no context requested)", "none"
        snippets = self.context.retrieve(query, limit=task.get("context_limit", 12))
        provider = getattr(self.context, "active", None)
        provider_name = getattr(provider, "name", None) or self.context.manifest().get(
            "active_provider"
        ) or "none"
        return self.context.render(snippets), str(provider_name)

    def _render(self, instruction: str, task: dict[str, Any]) -> tuple[str, str]:
        context_text, provider = self._retrieve(task)
        prompt = TASK_TEMPLATE.format(
            instruction=instruction,
            provider=provider,
            context=context_text,
            # Session data is fixture text, but it is still untrusted input to a
            # model call — redact it on the same boundary as retrieved context.
            session_data=redact(str(task.get("session_data", "(none)"))),
            request=task.get("request", ""),
        )
        return prompt, context_text

    def _trace(self, record: dict[str, Any]) -> None:
        if self.trace_path is None:
            return
        self.trace_path.parent.mkdir(parents=True, exist_ok=True)
        with self.trace_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, default=str) + "\n")

    # -- GEPAAdapter --------------------------------------------------------
    def evaluate(
        self,
        batch: list[dict[str, Any]],
        candidate: dict[str, str],
        capture_traces: bool = False,
    ) -> EvaluationBatch:
        outputs: list[str] = []
        scores: list[float] = []
        trajectories: list[dict[str, Any]] = []

        for task in batch:
            component = task.get("component")
            if component not in candidate:
                # Systemic: the candidate does not describe the system under
                # test. Raising is correct here; a score would hide a wiring bug.
                raise KeyError(
                    f"task {task.get('id')!r} targets component {component!r}, "
                    f"absent from candidate {sorted(candidate)}"
                )

            started = time.monotonic()
            prompt, context_text = self._render(candidate[component], task)
            try:
                raw = self.task_lm(prompt)
                output = (raw if isinstance(raw, str) else str(raw))[: self.max_output_chars]
                result: RubricResult = score_output(output, task, context_text)
                error = ""
            except SYSTEMIC_ERRORS:
                # Stop the run. Containing this would turn a spend ceiling into
                # an all-zero score landscape the engine would keep exploring.
                self._trace(
                    {"kind": "systemic_abort", "task_id": task.get("id"), "component": component}
                )
                raise
            except Exception as exc:  # noqa: BLE001 - protocol requires containment
                # Per the adapter protocol: a failing example scores 0 and
                # explains itself; it never takes the iteration down with it.
                output = ""
                result = failure_result(f"execution failed: {type(exc).__name__}: {exc}")
                error = f"{type(exc).__name__}: {exc}"

            self.metric_calls += 1
            outputs.append(output)
            scores.append(result.score)
            trajectory = {
                "task_id": task.get("id"),
                "component": component,
                "prompt": prompt,
                "output": output,
                "context": context_text,
                "error": error,
                "elapsed_s": round(time.monotonic() - started, 4),
                **result.as_dict(),
            }
            trajectories.append(trajectory)
            self._trace({"kind": "evaluate", **trajectory})

        return EvaluationBatch(
            outputs=outputs,
            scores=scores,
            trajectories=trajectories if capture_traces else None,
            num_metric_calls=len(batch),
        )

    def make_reflective_dataset(
        self,
        candidate: dict[str, str],
        eval_batch: EvaluationBatch,
        components_to_update: list[str],
    ) -> dict[str, list[dict[str, Any]]]:
        """Build the per-component record set the reflection model reads.

        Only imperfect examples are included: a passing example contributes no
        signal about what to change, and every record costs reflection tokens.
        """
        dataset: dict[str, list[dict[str, Any]]] = {component: [] for component in components_to_update}
        for trajectory in eval_batch.trajectories or []:
            component = trajectory.get("component")
            if component not in dataset:
                continue
            if trajectory.get("score", 0.0) >= 1.0:
                continue
            checks = trajectory.get("checks", [])
            feedback_lines = [
                f"- [{check['name']}] {check['feedback']}"
                for check in checks
                if check.get("feedback") and check.get("score", 1.0) < 1.0
            ]
            dataset[component].append(
                {
                    "Inputs": trajectory.get("prompt", ""),
                    "Generated Outputs": trajectory.get("output", ""),
                    "Feedback": "\n".join(feedback_lines)
                    or trajectory.get("error")
                    or "Scored below the ceiling; tighten the instruction.",
                }
            )
        self._trace(
            {
                "kind": "reflective_dataset",
                "components": {name: len(records) for name, records in dataset.items()},
            }
        )
        return dataset
