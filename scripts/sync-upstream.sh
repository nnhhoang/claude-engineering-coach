#!/usr/bin/env bash
#
# Re-vendor core/ from upstream microsoft/ai-engineering-coach.
#
# Mechanizes the process documented in VENDOR.md:
#   1. copy src/core/** from the given upstream ref (minus exclusions)
#   2. move src/mcp/formatters.ts -> core/formatters.ts, patching imports
#   3. re-apply our local security patches from patches/*.patch
#   4. bump the pin recorded in VENDOR.md
#   5. rebuild the bundle and run the full test suite
#
# Usage:
#   scripts/sync-upstream.sh [ref]     # default: upstream/main
#
# The upstream remote is added on first use (fetch-only). If a patch no
# longer applies, the script retries with --3way to leave conflict markers,
# then exits non-zero: resolve by hand, regenerate the patch
# (git diff -- <file> > patches/<name>.patch), and re-run.

set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

UPSTREAM_URL='https://github.com/microsoft/ai-engineering-coach.git'
REF="${1:-upstream/main}"

# --- 0. upstream remote (fetch-only) --------------------------------------
if ! git remote get-url upstream >/dev/null 2>&1; then
  git remote add upstream "$UPSTREAM_URL"
  git remote set-url --push upstream DISABLED
fi
git fetch --quiet upstream

HASH="$(git rev-parse --verify "${REF}^{commit}")"
echo "Vendoring from upstream commit ${HASH}"

# --- 1+2. extract the vendored subset -------------------------------------
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git archive "$HASH" src/core src/mcp/formatters.ts | tar -x -C "$TMP"

# Exclusions per VENDOR.md: the VS Code-only rule compiler, tests, benches.
find "$TMP/src/core" \( -name 'rule-compiler.ts' -o -name '*.test.ts' -o -name '*.bench.ts' \) -delete

# formatters.ts moves from src/mcp/ into core/, so its ../core/ imports
# become ./ imports.
sed "s|from '\.\./core/|from './|g" "$TMP/src/mcp/formatters.ts" > "$TMP/src/core/formatters.ts"

# Replace core/ wholesale -- it is 100% vendored content.
rm -rf core
mv "$TMP/src/core" core

# --- 3. re-apply local security patches -----------------------------------
for p in patches/*.patch; do
  if git apply "$p" 2>/dev/null; then
    echo "applied  $p"
  elif git apply --3way "$p"; then
    echo "applied  $p (3-way)"
  else
    echo "FAILED   $p -- upstream drifted under the patch." >&2
    echo "Resolve by hand, then: git diff -- <file> > $p  and re-run." >&2
    exit 1
  fi
done

# --- 4. record the new pin -------------------------------------------------
sed -i.bak -E \
  -e "s|^- Upstream commit: .*|- Upstream commit: \`${HASH}\`|" \
  -e "s|^- Vendored on: .*|- Vendored on: $(date +%F)|" \
  VENDOR.md && rm -f VENDOR.md.bak

# --- 5. rebuild + verify ---------------------------------------------------
npm run build
npx vitest run

echo
echo "Sync complete at ${HASH}. Review with: git diff --stat"
