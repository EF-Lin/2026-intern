#!/usr/bin/env bash
# Session start check: sync deps, run tests, lint, syntax-check web/js, report local data.
# Run from anywhere: bash init.sh   (Git Bash on Windows works). Starts no server and writes nothing in the repo.
set -u
cd "$(dirname "$0")"
fail=0

echo "== uv sync"
uv sync --quiet || fail=1

echo "== pytest"
uv run pytest -q 2>&1 | tail -n 3
[ "${PIPESTATUS[0]}" -eq 0 ] || fail=1

echo "== ruff"
uv run ruff check . --quiet && echo "ruff: clean" || fail=1

echo "== node --check web/js"
if command -v node >/dev/null 2>&1; then
  tmp="$(mktemp -d)"
  for f in web/js/*.js; do
    cp "$f" "$tmp/$(basename "$f" .js).mjs"
    node --check "$tmp/$(basename "$f" .js).mjs" || { echo "syntax error: $f"; fail=1; }
  done
  rm -rf "$tmp"
else
  echo "node not found, skipped"
fi

echo "== local data (gitignored)"
for d in data/*/; do [ -d "$d" ] && echo "MiniSEED: $d ($(ls "$d" | wc -l) files)"; done
for d in web/data/*/; do [ -d "$d" ] && echo "site data: $d"; done
[ -f asset/fiber_geometry.csv ] && echo "asset/fiber_geometry.csv present" || echo "asset/fiber_geometry.csv missing (web_day needs it)"

echo "== open features"
uv run python -c "import json; [print(' -', f['id'], '|', f['description'][:90]) for f in json.load(open('feature_list.json', encoding='utf-8'))['features'] if not f['passes']]"

echo "== plans (not done / abandoned)"
for f in plans/*.md; do
  [ -f "$f" ] || continue
  [ "$(basename "$f")" = TEMPLATE.md ] && continue
  st="$(grep -m1 -o 'Status: [a-z]*' "$f" | cut -d' ' -f2)"
  case "$st" in done|abandoned) ;; *) echo " - $f (${st:-no status})" ;; esac
done

echo "== research (local only)"
main="$(git worktree list --porcelain | head -1 | cut -c10-)"  # research/ exists only in the main folder
if [ -f "$main/research/index.py" ]; then
  echo "$main/research"
  uv run python "$main/research/index.py" --check || fail=1
else
  echo "no research/ folder in $main"
fi

echo "== git"
git status --short
git log --oneline -5

[ "$fail" -eq 0 ] && echo "init.sh: OK" || echo "init.sh: FAILED (see above)"
exit "$fail"
