"""`coach-gepa` — the operator interface.

The command set enforces the order of operations that makes an autonomous
optimizer safe to run:

    doctor    what is installed, what will retrieve context, what a call costs
    estimate  worst-case spend for a run, calling nothing
    optimize  run GEPA; writes ONLY into optimizer/runs/<id>/
    diff      review the proposed prompt change as a unified diff
    apply     write it into the repo, behind every gate in sandbox.py
    rollback  restore the backup taken during apply

`optimize` never writes to a tracked file. That separation is the point: the
model proposes into a run directory, a human reads a diff, and a second
explicit command commits the change. There is no flag that fuses the two.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from . import GEPA_PIN, __version__
from .adapter import CoachPromptAdapter
from .budget import BudgetExceeded, CostGovernor, OptimizerDisabled, estimate_run, price_for
from .context import CodebaseContext
from .lm import LMError, build_lm
from .sandbox import ConcurrentEditError, Sandbox, SandboxViolation, load_targets
from .tasks import components_used, load_tasks, split_tasks

DEFAULT_MAX_METRIC_CALLS = 60
DEFAULT_MAX_COST_USD = 5.0
DEFAULT_MAX_CALLS = 400


def repo_root_from(start: Path) -> Path:
    for candidate in [start, *start.parents]:
        if (candidate / ".git").exists() or (candidate / "package.json").is_file():
            return candidate
    return start


class DryRunLM:
    """Deterministic stand-in that exercises the full pipeline for free.

    It answers using the retrieved context so grounding checks behave
    realistically — a dry run that always scored 0 would prove nothing about
    the wiring.
    """

    name = "dry-run"

    def __call__(self, prompt: Any) -> str:
        text = prompt if isinstance(prompt, str) else str(prompt)
        paths: list[str] = []
        for line in text.splitlines():
            if ":" in line and "/" in line.split(":")[0]:
                candidate = line.split(":")[0].strip()
                if "." in candidate and candidate not in paths:
                    paths.append(candidate)
        citation = paths[0] if paths else "(no context)"
        return (
            "## Findings\nDry-run output produced without calling a model.\n"
            f"Evidence: 1 signal in {citation}.\n"
            "## Recommendations\n1. This is a plumbing check, not advice.\n"
        )


# -- guards -----------------------------------------------------------------
def assert_enabled(repo_root: Path) -> None:
    """Kill switch. Either form disables every model-calling subcommand."""
    if os.environ.get("COACH_GEPA_DISABLE", "").strip() not in ("", "0", "false"):
        raise OptimizerDisabled("COACH_GEPA_DISABLE is set; refusing to run.")
    marker = repo_root / "optimizer" / "DISABLED"
    if marker.is_file():
        raise OptimizerDisabled(f"{marker} exists; refusing to run. Delete it to re-enable.")


def run_dir_for(repo_root: Path, run_id: str) -> Path:
    return repo_root / "optimizer" / "runs" / run_id


def load_run(repo_root: Path, run_id: str) -> dict[str, Any]:
    path = run_dir_for(repo_root, run_id) / "manifest.json"
    if not path.is_file():
        raise SystemExit(f"no such run: {run_id} (looked for {path})")
    return json.loads(path.read_text(encoding="utf-8"))


def latest_run_id(repo_root: Path) -> str:
    runs = sorted((repo_root / "optimizer" / "runs").glob("*/manifest.json"))
    if not runs:
        raise SystemExit("no runs found; run `optimize` first")
    return runs[-1].parent.name


# -- subcommands ------------------------------------------------------------
def cmd_doctor(args: argparse.Namespace) -> int:
    repo_root = args.repo_root
    print(f"coach-gepa {__version__}  (repo: {repo_root})")

    try:
        import gepa

        installed = getattr(gepa, "__version__", "unknown")
        from importlib.metadata import version as pkg_version

        try:
            installed = pkg_version("gepa")
        except Exception:  # noqa: BLE001 - metadata is best-effort
            pass
        marker = "ok" if installed == GEPA_PIN else f"DRIFT (pinned {GEPA_PIN})"
        print(f"  gepa: {installed}  [{marker}]")
    except ImportError:
        print("  gepa: NOT INSTALLED — run scripts/optimizer.sh setup")
        return 1

    try:
        targets = load_targets(args.targets)
        sandbox = Sandbox(repo_root, targets)
        print(f"  targets: {len(targets)} component(s)")
        for component, path in sorted(sandbox.allowlist.items()):
            print(f"    {component:12s} -> {path.relative_to(repo_root)}")
    except (OSError, ValueError, SandboxViolation) as exc:
        print(f"  targets: INVALID — {exc}")
        return 1

    clean, dirty = sandbox.git_is_clean()
    print(f"  git tree: {'clean' if clean else 'DIRTY (apply will refuse)'}")
    if not clean:
        for line in dirty.splitlines()[:5]:
            print(f"    {line}")

    context = CodebaseContext(repo_root)
    active = context.resolve()
    print(f"  context provider: {active.name if active else 'NONE (retrieval disabled)'}")
    for probe in context.probes:
        state = "available" if probe.available else "unavailable"
        print(f"    {probe.provider:18s} {state:12s} {probe.detail}")

    for label, model in (("task", args.task_model), ("reflection", args.reflection_model)):
        price = price_for(model)
        print(
            f"  {label} model: {model}  "
            f"(${price.input_per_mtok}/Mtok in, ${price.output_per_mtok}/Mtok out)"
        )

    try:
        assert_enabled(repo_root)
        print("  kill switch: not engaged")
    except OptimizerDisabled as exc:
        print(f"  kill switch: ENGAGED — {exc}")
    return 0


def cmd_estimate(args: argparse.Namespace) -> int:
    targets = load_targets(args.targets)
    tasks = load_tasks(args.tasks)
    train, val = split_tasks(tasks)
    estimate = estimate_run(
        max_metric_calls=args.max_metric_calls,
        n_components=len(targets),
        task_model=args.task_model,
        reflection_model=args.reflection_model,
        minibatch_size=args.minibatch_size,
    )
    print(f"tasks: {len(tasks)} ({len(train)} train / {len(val)} val), components: {len(targets)}")
    print(estimate.render())
    if estimate.total_cost_usd > args.max_cost:
        print(
            f"\nWARNING: worst case ${estimate.total_cost_usd:.2f} exceeds the "
            f"--max-cost ceiling of ${args.max_cost:.2f}. The run would stop early when "
            f"the ceiling is reached; lower --max-metric-calls to finish inside it."
        )
    return 0


def cmd_optimize(args: argparse.Namespace) -> int:
    import gepa

    repo_root = args.repo_root
    assert_enabled(repo_root)

    targets = load_targets(args.targets)
    sandbox = Sandbox(repo_root, targets)
    tasks = load_tasks(args.tasks)

    declared = {target.component for target in targets}
    used = components_used(tasks)
    if not used <= declared:
        raise SystemExit(f"tasks reference undeclared components: {sorted(used - declared)}")

    train, val = split_tasks(tasks)
    run_id = args.run_id or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    run_dir = run_dir_for(repo_root, run_id)
    run_dir.mkdir(parents=True, exist_ok=True)

    pinned = sandbox.pin()
    seed_candidate = sandbox.seed_candidate()

    context = CodebaseContext(repo_root)
    context.resolve()

    if args.dry_run:
        task_lm: Any = DryRunLM()
        reflection_lm: Any = DryRunLM()
        task_model = reflection_model = "fake/deterministic"
    else:
        task_model, reflection_model = args.task_model, args.reflection_model
        # LMError propagates to main(), which reports it and exits 1. A run that
        # cannot build its models must fail before it creates a run directory.
        task_lm = build_lm(task_model)
        reflection_lm = build_lm(reflection_model)

    ledger = run_dir / "ledger.jsonl"
    governed_task_lm = CostGovernor(
        task_lm,
        model=task_model,
        max_cost_usd=args.max_cost * 0.7,
        max_calls=args.max_calls,
        label="task-lm",
        ledger_path=ledger,
    )
    governed_reflection_lm = CostGovernor(
        reflection_lm,
        model=reflection_model,
        max_cost_usd=args.max_cost * 0.3,
        max_calls=args.max_calls,
        label="reflection-lm",
        ledger_path=ledger,
    )

    adapter = CoachPromptAdapter(
        governed_task_lm, context, trace_path=run_dir / "trace.jsonl"
    )

    manifest: dict[str, Any] = {
        "run_id": run_id,
        "optimizer_version": __version__,
        "gepa_pin": GEPA_PIN,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": args.seed,
        "dry_run": args.dry_run,
        "task_model": task_model,
        "reflection_model": reflection_model,
        "max_metric_calls": args.max_metric_calls,
        "max_cost_usd": args.max_cost,
        "tasks": {"total": len(tasks), "train": len(train), "val": len(val)},
        "components": sorted(seed_candidate),
        "pinned_hashes": pinned,
        "context": context.manifest(),
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    status, error = "completed", ""
    best_candidate: dict[str, str] = dict(seed_candidate)
    best_score: float | None = None
    try:
        result = gepa.optimize(
            seed_candidate=seed_candidate,
            trainset=train,
            valset=val,
            adapter=adapter,
            reflection_lm=governed_reflection_lm,
            max_metric_calls=args.max_metric_calls,
            reflection_minibatch_size=args.minibatch_size,
            display_progress_bar=False,
            seed=args.seed,
            raise_on_exception=True,
            run_dir=str(run_dir / "gepa"),
        )
        best_candidate = dict(result.best_candidate)
        scores = list(result.val_aggregate_scores or [])
        best_score = scores[result.best_idx] if scores else None
        manifest["candidates_explored"] = len(result.candidates)
    except BudgetExceeded as exc:
        # A stopped run is a normal outcome, not a crash: the seed prompt stays
        # the best known candidate and the trace explains how far it got.
        status, error = "stopped_on_budget", str(exc)
    except Exception as exc:  # noqa: BLE001 - a failed run must still leave evidence
        status, error = "failed", f"{type(exc).__name__}: {exc}"

    manifest.update(
        {
            "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": status,
            "error": error,
            "best_val_score": best_score,
            "metric_calls_made": adapter.metric_calls,
            "usage": {
                "task_lm": governed_task_lm.snapshot(),
                "reflection_lm": governed_reflection_lm.snapshot(),
            },
        }
    )
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (run_dir / "best.json").write_text(json.dumps(best_candidate, indent=2) + "\n", encoding="utf-8")
    sandbox.stage(run_dir, best_candidate)

    spend = governed_task_lm.total_cost + governed_reflection_lm.total_cost
    print(f"run {run_id}: {status}")
    if error:
        print(f"  {error}")
    print(f"  metric calls: {adapter.metric_calls}   spend: ${spend:.4f}")
    if best_score is not None:
        print(f"  best validation score: {best_score:.4f}")
    changed = [c for c, text in best_candidate.items() if text != seed_candidate[c]]
    print(f"  components changed: {', '.join(changed) if changed else '(none)'}")
    print(f"\nReview:  coach-gepa diff --run {run_id}")
    print(f"Apply:   coach-gepa apply --run {run_id} --yes")
    return 0 if status != "failed" else 1


def cmd_diff(args: argparse.Namespace) -> int:
    repo_root = args.repo_root
    run_id = args.run or latest_run_id(repo_root)
    sandbox = Sandbox(repo_root, load_targets(args.targets))
    best = json.loads((run_dir_for(repo_root, run_id) / "best.json").read_text(encoding="utf-8"))
    diff = sandbox.diff(best)
    print(diff if diff.strip() else f"run {run_id}: best candidate is identical to the committed prompts")
    return 0


def cmd_apply(args: argparse.Namespace) -> int:
    repo_root = args.repo_root
    run_id = args.run or latest_run_id(repo_root)
    run_dir = run_dir_for(repo_root, run_id)
    manifest = load_run(repo_root, run_id)
    sandbox = Sandbox(repo_root, load_targets(args.targets))
    best = json.loads((run_dir / "best.json").read_text(encoding="utf-8"))

    if manifest.get("status") == "failed" and not args.force:
        raise SystemExit(
            f"run {run_id} failed ({manifest.get('error')}); its candidate was never fully "
            f"validated. Re-run, or pass --force if you have read the diff and want it anyway."
        )
    try:
        written = sandbox.apply(
            best,
            run_dir=run_dir,
            pinned=manifest["pinned_hashes"],
            confirm=args.yes,
            allow_dirty=args.allow_dirty,
        )
    except (SandboxViolation, ConcurrentEditError) as exc:
        raise SystemExit(f"refused: {exc}") from exc

    if not written:
        print(f"run {run_id}: nothing to apply (candidate matches the committed prompts)")
        return 0
    for path in written:
        print(f"applied {path.relative_to(repo_root)}")
    print(f"\nBackups in {(run_dir / 'backup').relative_to(repo_root)}")
    print(f"Undo:  coach-gepa rollback --run {run_id}")
    print("Review the diff and run the test suite before committing.")
    return 0


def cmd_rollback(args: argparse.Namespace) -> int:
    repo_root = args.repo_root
    run_id = args.run or latest_run_id(repo_root)
    sandbox = Sandbox(repo_root, load_targets(args.targets))
    try:
        restored = sandbox.rollback(run_dir_for(repo_root, run_id))
    except SandboxViolation as exc:
        raise SystemExit(f"refused: {exc}") from exc
    for path in restored:
        print(f"restored {path.relative_to(repo_root)}")
    return 0


# -- entry point ------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    # Shared options are attached to BOTH the top-level parser and every
    # subparser, so `coach-gepa --seed 1 optimize` and
    # `coach-gepa optimize --seed 1` both work. Defaults are SUPPRESSed here and
    # supplied once via set_defaults, so a value given before the subcommand is
    # not silently overwritten by the subparser's default.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo-root", type=Path, default=argparse.SUPPRESS)
    common.add_argument("--targets", type=Path, default=argparse.SUPPRESS)
    common.add_argument("--tasks", type=Path, default=argparse.SUPPRESS)
    common.add_argument("--task-model", default=argparse.SUPPRESS)
    common.add_argument("--reflection-model", default=argparse.SUPPRESS)
    common.add_argument("--max-metric-calls", type=int, default=argparse.SUPPRESS)
    common.add_argument("--max-cost", type=float, default=argparse.SUPPRESS)
    common.add_argument("--max-calls", type=int, default=argparse.SUPPRESS)
    common.add_argument("--minibatch-size", type=int, default=argparse.SUPPRESS)
    common.add_argument("--seed", type=int, default=argparse.SUPPRESS)

    # NB: do not call parser.set_defaults() for any of the shared options.
    # set_defaults() mutates `action.default` on the action objects, and
    # `parents=` shares those objects with every subparser — so a default set
    # here would replace SUPPRESS on the subparser's copy, and the subcommand
    # would overwrite a value the user passed BEFORE it
    # (`--repo-root X optimize` silently became repo_root=None). Defaults are
    # resolved once in main() instead.
    parser = argparse.ArgumentParser(prog="coach-gepa", description=__doc__, parents=[common])

    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", parents=[common]).set_defaults(func=cmd_doctor)
    sub.add_parser("estimate", parents=[common]).set_defaults(func=cmd_estimate)

    optimize = sub.add_parser("optimize", parents=[common])
    optimize.add_argument("--run-id", default=None)
    optimize.add_argument(
        "--dry-run",
        action="store_true",
        help="exercise the whole pipeline with a deterministic offline model (no spend)",
    )
    optimize.set_defaults(func=cmd_optimize)

    diff = sub.add_parser("diff", parents=[common])
    diff.add_argument("--run", default=None)
    diff.set_defaults(func=cmd_diff)

    apply_cmd = sub.add_parser("apply", parents=[common])
    apply_cmd.add_argument("--run", default=None)
    apply_cmd.add_argument("--yes", action="store_true", help="required; there is no default-yes")
    apply_cmd.add_argument("--allow-dirty", action="store_true")
    apply_cmd.add_argument("--force", action="store_true", help="apply a candidate from a failed run")
    apply_cmd.set_defaults(func=cmd_apply)

    rollback = sub.add_parser("rollback", parents=[common])
    rollback.add_argument("--run", default=None)
    rollback.set_defaults(func=cmd_rollback)
    return parser


SHARED_DEFAULTS: dict[str, Any] = {
    "repo_root": None,
    "targets": None,
    "tasks": None,
    "task_model": "claude-haiku-4-5",
    "reflection_model": "claude-sonnet-5",
    "max_metric_calls": DEFAULT_MAX_METRIC_CALLS,
    "max_cost": DEFAULT_MAX_COST_USD,
    "max_calls": DEFAULT_MAX_CALLS,
    "minibatch_size": 3,
    "seed": 0,
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    for name, fallback in SHARED_DEFAULTS.items():
        if not hasattr(args, name):
            setattr(args, name, fallback)

    args.repo_root = (args.repo_root or repo_root_from(Path.cwd())).resolve()
    args.targets = args.targets or args.repo_root / "optimizer" / "targets.json"
    args.tasks = args.tasks or args.repo_root / "optimizer" / "tasks" / "coaching.jsonl"
    try:
        return int(args.func(args))
    except OptimizerDisabled as exc:
        print(f"disabled: {exc}", file=sys.stderr)
        return 2
    except (SandboxViolation, ConcurrentEditError, LMError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
