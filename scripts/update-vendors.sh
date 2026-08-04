#!/usr/bin/env bash
# Bump vendor skill libraries to upstream HEAD, reindex, test, show the diff.
# Review the output, then: git add vendor .gitmodules && git commit
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== current -> upstream =="
git submodule foreach --quiet '
  git fetch -q origin
  head=$(git rev-parse --short HEAD)
  up=$(git rev-parse --short origin/HEAD 2>/dev/null || git rev-parse --short FETCH_HEAD)
  echo "$name: $head -> $up"
'

git submodule update --remote --quiet

echo "== reindex =="
python3 lib/cli.py index

echo "== core skill tests =="
python3 lib/cli.py test --all

echo "== pending pin changes =="
git status --short vendor/ || true
echo "Review above, then: git add vendor .gitmodules && git commit -m 'chore: bump vendor skill pins'"
