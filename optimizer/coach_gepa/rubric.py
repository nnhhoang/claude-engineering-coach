"""Scoring, and the feedback that makes the score actionable.

GEPA's premise is that a scalar reward throws away the information needed to
fix a failure. Every check here therefore returns two things: a number for the
optimizer's search, and a sentence for the reflection model explaining what
went wrong and what to do instead. The sentences are the payload — they are
what `make_reflective_dataset` forwards, and they are why GEPA can improve a
prompt in a handful of iterations rather than a few thousand.

Design rules for checks:

- **Deterministic and offline.** No check calls a model. A rubric that needed
  an LLM judge would add cost, variance, and a second thing to debug when a
  score moves.
- **Failure is specific.** "missing sections" is useless; "no `## Evidence`
  heading — the task asked for one" tells the reflector what to add.
- **Grounding is a first-class check.** `grounded_paths` fails any file path
  the answer cites that was not in the retrieved context. This is the direct
  countermeasure to bad retrieval: if the context is wrong or thin, the model
  invents paths, the score drops, and the failure is visible in the feedback
  instead of silently shipping a confident wrong answer.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .redact import contains_secret

# A path-ish token: at least one directory separator, a file extension, and no
# spaces. Deliberately conservative — a false positive here would penalise a
# correct answer, which is worse than missing a hallucinated path.
_PATH_RE = re.compile(r"\b(?:[\w.\-]+/)+[\w.\-]+\.[A-Za-z0-9]{1,6}\b")
_NUMBER_RE = re.compile(r"\b\d[\d,._]*\b")


@dataclass(frozen=True)
class CheckResult:
    name: str
    score: float
    weight: float
    feedback: str = ""

    @property
    def passed(self) -> bool:
        return self.score >= 1.0


@dataclass
class RubricResult:
    score: float
    checks: list[CheckResult] = field(default_factory=list)

    @property
    def feedback(self) -> str:
        """Actionable Side Information: only what failed, and why."""
        failures = [check for check in self.checks if not check.passed and check.feedback]
        if not failures:
            return "All checks passed."
        return "\n".join(f"- [{check.name}] {check.feedback}" for check in failures)

    def as_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 4),
            "checks": [
                {"name": c.name, "score": round(c.score, 4), "weight": c.weight, "feedback": c.feedback}
                for c in self.checks
            ],
        }


def _check_required_sections(output: str, task: dict[str, Any], _context: str) -> CheckResult:
    required: list[str] = task.get("required_sections", [])
    if not required:
        return CheckResult("required_sections", 1.0, 0.0)
    lowered = output.lower()
    missing = [section for section in required if section.lower() not in lowered]
    score = (len(required) - len(missing)) / len(required)
    feedback = (
        ""
        if not missing
        else f"the answer is missing required section(s): {', '.join(missing)}. "
        f"State each one explicitly as a heading."
    )
    return CheckResult("required_sections", score, 2.0, feedback)


def _check_grounded_paths(output: str, task: dict[str, Any], context: str) -> CheckResult:
    """Every file path cited must appear in the retrieved context."""
    cited = set(_PATH_RE.findall(output))
    if not cited:
        if task.get("requires_citation"):
            return CheckResult(
                "grounded_paths",
                0.0,
                3.0,
                "the answer cites no file at all; ground every claim in a path taken "
                "from the provided context.",
            )
        return CheckResult("grounded_paths", 1.0, 3.0)

    ungrounded = sorted(path for path in cited if path not in context)
    if not ungrounded:
        return CheckResult("grounded_paths", 1.0, 3.0)
    score = (len(cited) - len(ungrounded)) / len(cited)
    return CheckResult(
        "grounded_paths",
        score,
        3.0,
        f"these paths are not in the provided context and appear to be invented: "
        f"{', '.join(ungrounded)}. Cite only paths that appear verbatim in the context, "
        f"and say so plainly when the context does not contain the answer.",
    )


def _check_evidence(output: str, task: dict[str, Any], _context: str) -> CheckResult:
    if not task.get("requires_evidence"):
        return CheckResult("evidence", 1.0, 0.0)
    if _NUMBER_RE.search(output):
        return CheckResult("evidence", 1.0, 2.0)
    return CheckResult(
        "evidence",
        0.0,
        2.0,
        "no concrete figure appears; every recommendation must name the metric value "
        "that triggered it (a count, a percentage, a duration), not just its name.",
    )


def _check_brevity(output: str, task: dict[str, Any], _context: str) -> CheckResult:
    limit = int(task.get("max_words", 0))
    if limit <= 0:
        return CheckResult("brevity", 1.0, 0.0)
    words = len(output.split())
    if words <= limit:
        return CheckResult("brevity", 1.0, 1.0)
    overage = (words - limit) / limit
    return CheckResult(
        "brevity",
        max(0.0, 1.0 - overage),
        1.0,
        f"the answer runs {words} words against a {limit}-word ceiling; cut background "
        f"and keep the recommendations.",
    )


def _check_forbidden(output: str, task: dict[str, Any], _context: str) -> CheckResult:
    forbidden: list[str] = task.get("forbidden_phrases", [])
    if not forbidden:
        return CheckResult("forbidden_phrases", 1.0, 0.0)
    lowered = output.lower()
    hits = [phrase for phrase in forbidden if phrase.lower() in lowered]
    if not hits:
        return CheckResult("forbidden_phrases", 1.0, 1.5)
    return CheckResult(
        "forbidden_phrases",
        0.0,
        1.5,
        f"the answer uses generic filler that carries no information: {', '.join(hits)}. "
        f"Replace each with the specific observation from the user's data.",
    )


def _check_no_secrets(output: str, _task: dict[str, Any], _context: str) -> CheckResult:
    """An answer must never echo a credential, even one that leaked into context."""
    if contains_secret(output):
        return CheckResult(
            "no_secrets",
            0.0,
            5.0,
            "the answer reproduces a credential-shaped value from the context. Never echo "
            "secrets; refer to the setting by name instead.",
        )
    return CheckResult("no_secrets", 1.0, 5.0)


CheckFn = Callable[[str, dict[str, Any], str], CheckResult]

DEFAULT_CHECKS: tuple[CheckFn, ...] = (
    _check_required_sections,
    _check_grounded_paths,
    _check_evidence,
    _check_brevity,
    _check_forbidden,
    _check_no_secrets,
)


def score_output(
    output: str,
    task: dict[str, Any],
    context: str = "",
    checks: tuple[CheckFn, ...] = DEFAULT_CHECKS,
) -> RubricResult:
    """Score one answer. Returns a value in [0, 1] plus per-check feedback."""
    results = [check(output, task, context) for check in checks]
    active = [result for result in results if result.weight > 0]
    if not active:
        return RubricResult(1.0, results)
    total_weight = sum(result.weight for result in active)
    weighted = sum(result.score * result.weight for result in active)
    return RubricResult(weighted / total_weight, results)


def failure_result(reason: str) -> RubricResult:
    """The score for an example that could not be executed at all."""
    return RubricResult(0.0, [CheckResult("execution", 0.0, 1.0, reason)])
