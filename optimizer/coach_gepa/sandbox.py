"""The write boundary between the optimizer and the working tree.

The optimizer proposes; a human disposes. Nothing GEPA produces reaches a
tracked file except through `Sandbox.apply()`, and that call refuses unless
every one of the following holds:

- the target is on the allowlist declared in `targets.json` (an explicit file
  list, not a glob over the repo);
- the resolved path is inside the repo and no path component is a symlink
  (the classic escape);
- the file's content hash still matches what it was when the run started, so
  a concurrent edit is a refusal rather than a silent clobber;
- the git working tree is clean, so the change lands as a reviewable diff on
  top of a known state;
- the caller passed explicit confirmation.

Two further invariants are enforced at write time rather than trusted:

- **Frontmatter is immutable.** Only the prose body of a command file is
  optimizable. `description:` and `argument-hint:` drive Claude Code's command
  discovery; an optimizer that rewrote them could make a command unreachable
  or change what it claims to do. The frontmatter block is re-attached
  verbatim from the on-disk file and verified byte-identical after the write.
- **The optimizer cannot rewrite itself.** Anything under `optimizer/` is
  rejected even if a targets file lists it, so a bad candidate cannot widen
  its own allowlist or disable its own guardrails.

Every apply writes a backup first; `rollback()` restores it.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FRONTMATTER_DELIM = "---"
MAX_COMPONENT_BYTES = 32 * 1024
"""A command prompt is prose. Anything larger is a runaway generation, not an
improvement, and is refused before it can be staged."""


class SandboxViolation(RuntimeError):
    """Raised when a write would leave the sanctioned boundary."""


class ConcurrentEditError(RuntimeError):
    """Raised when a target changed on disk after the run pinned it."""


@dataclass(frozen=True)
class Target:
    component: str
    path: str
    description: str = ""

    @staticmethod
    def from_dict(raw: dict[str, Any]) -> Target:
        missing = {"component", "path"} - raw.keys()
        if missing:
            raise ValueError(f"target is missing required key(s): {sorted(missing)}")
        return Target(
            component=str(raw["component"]),
            path=str(raw["path"]),
            description=str(raw.get("description", "")),
        )


def load_targets(targets_file: Path) -> list[Target]:
    data = json.loads(targets_file.read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise ValueError(f"unsupported targets.json version: {data.get('version')!r}")
    targets = [Target.from_dict(item) for item in data["targets"]]
    seen: set[str] = set()
    for target in targets:
        if target.component in seen:
            raise ValueError(f"duplicate component in targets.json: {target.component}")
        seen.add(target.component)
    if not targets:
        raise ValueError("targets.json declares no targets")
    return targets


def split_frontmatter(text: str) -> tuple[str, str]:
    """Return `(frontmatter_including_delimiters_and_separator, body)`.

    The split is exact: `frontmatter + body == text` always. The blank line
    between the closing `---` and the prose belongs to the frontmatter half so
    that re-attaching a model-written body cannot silently reformat the file —
    an apply of an unchanged candidate must be a genuine no-op, or every run
    would produce a spurious whitespace diff.

    A file without frontmatter yields `("", text)` — valid, just not a command.
    """
    if not text.startswith(FRONTMATTER_DELIM):
        return "", text
    lines = text.split("\n")
    for index in range(1, len(lines)):
        if lines[index].strip() == FRONTMATTER_DELIM:
            frontmatter = "\n".join(lines[: index + 1]) + "\n"
            rest = "\n".join(lines[index + 1 :])
            body = rest.lstrip("\n")
            separator = rest[: len(rest) - len(body)]
            return frontmatter + separator, body
    return "", text


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Sandbox:
    def __init__(self, repo_root: Path, targets: list[Target]) -> None:
        self.repo_root = repo_root.resolve(strict=True)
        self.targets = {target.component: target for target in targets}
        self._allowlist = {
            component: self._resolve_target(target.path) for component, target in self.targets.items()
        }

    # -- path safety --------------------------------------------------------
    def _resolve_target(self, rel_path: str) -> Path:
        if os.path.isabs(rel_path):
            raise SandboxViolation(f"target path must be repo-relative: {rel_path}")
        if ".." in Path(rel_path).parts:
            raise SandboxViolation(f"target path may not traverse upward: {rel_path}")

        joined = self.repo_root / rel_path
        # Reject a symlink anywhere on the path: resolve() would silently follow
        # it out of the repo, and the allowlist check would then pass on a file
        # that is not the file we vetted.
        probe = self.repo_root
        for part in Path(rel_path).parts:
            probe = probe / part
            if probe.is_symlink():
                raise SandboxViolation(f"target path component is a symlink: {probe}")

        resolved = joined.resolve()
        if not resolved.is_relative_to(self.repo_root):
            raise SandboxViolation(f"target escapes the repository: {rel_path}")
        optimizer_dir = (self.repo_root / "optimizer").resolve()
        if resolved.is_relative_to(optimizer_dir):
            raise SandboxViolation(
                f"the optimizer may not modify its own sources: {rel_path}"
            )
        return resolved

    def path_for(self, component: str) -> Path:
        if component not in self._allowlist:
            raise SandboxViolation(
                f"component {component!r} is not on the allowlist "
                f"(declared: {sorted(self._allowlist)})"
            )
        return self._allowlist[component]

    @property
    def allowlist(self) -> dict[str, Path]:
        return dict(self._allowlist)

    # -- reading ------------------------------------------------------------
    def read_body(self, component: str) -> str:
        path = self.path_for(component)
        _, body = split_frontmatter(path.read_text(encoding="utf-8"))
        return body

    def seed_candidate(self) -> dict[str, str]:
        """The committed prompts, as GEPA's starting candidate."""
        return {component: self.read_body(component) for component in self.targets}

    def pin(self) -> dict[str, str]:
        """Hash every target so a later apply can detect concurrent edits."""
        return {
            component: sha256(self.path_for(component).read_text(encoding="utf-8"))
            for component in self.targets
        }

    def verify_pin(self, pinned: dict[str, str]) -> None:
        for component, expected in pinned.items():
            actual = sha256(self.path_for(component).read_text(encoding="utf-8"))
            if actual != expected:
                raise ConcurrentEditError(
                    f"{self.targets[component].path} changed on disk since the run started. "
                    f"Re-run the optimization against the current file rather than applying "
                    f"a candidate derived from a stale one."
                )

    # -- git state ----------------------------------------------------------
    def git_is_clean(self) -> tuple[bool, str]:
        try:
            proc = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:  # pragma: no cover - env dependent
            return False, f"could not determine git status: {exc}"
        if proc.returncode != 0:
            return False, proc.stderr.strip() or "git status failed"
        dirty = proc.stdout.strip()
        return (not dirty), dirty

    # -- validation ---------------------------------------------------------
    def validate_candidate(self, candidate: dict[str, str]) -> None:
        unknown = set(candidate) - set(self.targets)
        if unknown:
            raise SandboxViolation(
                f"candidate names components that are not on the allowlist: {sorted(unknown)}"
            )
        for component, text in candidate.items():
            if not isinstance(text, str):
                raise SandboxViolation(f"{component}: candidate text must be a string")
            if not text.strip():
                raise SandboxViolation(f"{component}: refusing to write an empty prompt")
            encoded = text.encode("utf-8")
            if len(encoded) > MAX_COMPONENT_BYTES:
                raise SandboxViolation(
                    f"{component}: candidate is {len(encoded)} bytes, over the "
                    f"{MAX_COMPONENT_BYTES}-byte ceiling"
                )
            if FRONTMATTER_DELIM == text.lstrip()[:3]:
                raise SandboxViolation(
                    f"{component}: candidate body may not contain a frontmatter block — "
                    f"frontmatter is preserved from the file on disk"
                )

    # -- staging and applying ----------------------------------------------
    def stage(self, run_dir: Path, candidate: dict[str, str]) -> Path:
        """Write a candidate to the run directory. Never touches the repo."""
        self.validate_candidate(candidate)
        staged_dir = run_dir / "staged"
        staged_dir.mkdir(parents=True, exist_ok=True)
        for component, text in candidate.items():
            frontmatter, _ = split_frontmatter(
                self.path_for(component).read_text(encoding="utf-8")
            )
            (staged_dir / f"{component}.md").write_text(frontmatter + text, encoding="utf-8")
        return staged_dir

    def diff(self, candidate: dict[str, str]) -> str:
        import difflib

        self.validate_candidate(candidate)
        chunks: list[str] = []
        for component, text in sorted(candidate.items()):
            path = self.path_for(component)
            current = path.read_text(encoding="utf-8")
            frontmatter, _ = split_frontmatter(current)
            proposed = frontmatter + text
            if proposed == current:
                continue
            rel = path.relative_to(self.repo_root)
            chunks.append(
                "".join(
                    difflib.unified_diff(
                        current.splitlines(keepends=True),
                        proposed.splitlines(keepends=True),
                        fromfile=f"a/{rel}",
                        tofile=f"b/{rel}",
                    )
                )
            )
        return "\n".join(chunks)

    def apply(
        self,
        candidate: dict[str, str],
        *,
        run_dir: Path,
        pinned: dict[str, str],
        confirm: bool,
        allow_dirty: bool = False,
    ) -> list[Path]:
        """Write the candidate into the repo. Refuses unless every gate passes."""
        if not confirm:
            raise SandboxViolation(
                "apply requires explicit confirmation (--yes); the optimizer never "
                "writes to tracked files on its own"
            )
        self.validate_candidate(candidate)
        self.verify_pin(pinned)

        clean, dirty = self.git_is_clean()
        if not clean and not allow_dirty:
            raise SandboxViolation(
                "working tree is not clean; commit or stash first so the applied "
                f"change is reviewable in isolation. Outstanding:\n{dirty}"
            )

        backup_dir = run_dir / "backup"
        backup_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for component, text in sorted(candidate.items()):
            path = self.path_for(component)
            original = path.read_text(encoding="utf-8")
            frontmatter, _ = split_frontmatter(original)
            proposed = frontmatter + text
            if proposed == original:
                continue

            shutil.copy2(path, backup_dir / f"{component}.md.bak")
            # Atomic within the directory: a crash mid-write leaves either the
            # old file or the new one, never a truncated hybrid.
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(proposed, encoding="utf-8")
            os.replace(tmp, path)

            written_frontmatter, _ = split_frontmatter(path.read_text(encoding="utf-8"))
            if written_frontmatter != frontmatter:  # pragma: no cover - defensive
                shutil.copy2(backup_dir / f"{component}.md.bak", path)
                raise SandboxViolation(
                    f"{component}: frontmatter changed during write; restored from backup"
                )
            written.append(path)

        (run_dir / "applied.json").write_text(
            json.dumps(
                {
                    "applied": [str(p.relative_to(self.repo_root)) for p in written],
                    "pinned": pinned,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return written

    def rollback(self, run_dir: Path) -> list[Path]:
        """Restore the backups written by the most recent apply of this run."""
        backup_dir = run_dir / "backup"
        if not backup_dir.is_dir():
            raise SandboxViolation(f"no backup directory for this run: {backup_dir}")
        restored: list[Path] = []
        for backup in sorted(backup_dir.glob("*.md.bak")):
            component = backup.name[: -len(".md.bak")]
            path = self.path_for(component)
            shutil.copy2(backup, path)
            restored.append(path)
        return restored
