#!/usr/bin/env bash
# Bootstrap + entry point for the GEPA prompt optimizer.
#
# The optimizer is a Python dev-time tool living beside a Node project. This
# script owns the seam: it creates an isolated venv under optimizer/.venv,
# installs the pinned gepa release, and forwards everything else to the CLI.
# Nothing here is needed to run the plugin itself.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$REPO_ROOT/optimizer/.venv"
PY="$VENV/bin/python"

find_python() {
  for candidate in python3.12 python3.11 python3.13 python3.14 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then echo "$candidate"; return 0; fi
  done
  echo "error: no python3 on PATH (the optimizer needs Python >= 3.10)" >&2
  return 1
}

setup() {
  local python_bin
  python_bin="$(find_python)"
  echo "creating venv at optimizer/.venv using $python_bin"
  "$python_bin" -m venv "$VENV"
  "$VENV/bin/pip" install --quiet --upgrade pip
  "$VENV/bin/pip" install --quiet -r "$REPO_ROOT/optimizer/requirements.txt"
  echo "installed:"
  "$VENV/bin/pip" list --format=freeze | grep -E '^(gepa|pytest)=' || true
  echo
  echo "next:  ./scripts/optimizer.sh doctor"
}

ensure_venv() {
  if [[ ! -x "$PY" ]]; then
    echo "optimizer venv missing — run: ./scripts/optimizer.sh setup" >&2
    exit 1
  fi
}

case "${1:-}" in
  setup)
    setup
    ;;
  test)
    ensure_venv
    shift
    cd "$REPO_ROOT/optimizer" && exec "$PY" -m pytest "$@"
    ;;
  "")
    echo "usage: ./scripts/optimizer.sh {setup|test|doctor|estimate|optimize|diff|apply|rollback} [args]" >&2
    exit 1
    ;;
  *)
    ensure_venv
    cd "$REPO_ROOT/optimizer" && exec "$PY" -m coach_gepa.cli --repo-root "$REPO_ROOT" "$@"
    ;;
esac
