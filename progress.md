# Progress log

Newest session first. Each entry: date, what changed (commits), state of `feature_list.json`, what is next.
Keep entries short; details belong in commit messages and AGENTS.md.

## 2026-12-19: logging
- `src/utils/log.py` rewritten (`start_log(level, filename)`, quiets matplotlib / numba / …); every `print` in `src/` and `data.py` now a module logger; `@timer` logs; entry points call `start_log()`. New `tests/utils/test_log.py`.
- State: `uv run pytest` 103 passed, 6 skipped; `utils-logging` passes (web_demo check).
- Open: unchanged (`plot-finger-gif`, `task-phasenet`, `web-arrivals-direction`, `web-quantise-flat`).

## 2026-12-19: harness files
- Added `feature_list.json`, `progress.md`, `init.sh`, and the "Session workflow" rules in AGENTS.md.
- Added pytest as a dev dependency (`uv add --dev pytest`): it was only hand-installed in `.venv`, so `uv sync` removed it and `uv run pytest` fell back to a global pytest without dascore.
- State: `bash init.sh` OK; `uv run pytest` 100 passed, 6 skipped (data-dependent `test_search.py` skips here), RuntimeWarnings from `src/web/store.py:26`.
- Untracked, not mine: `src/utils/log.py` (`start_log`, not wired into any task yet). Ask the user before touching it.
- Open (`passes: false`): `plot-finger-gif`, `task-phasenet` (needs DAS_ML), `web-arrivals-direction`, `web-quantise-flat`.
- Next: whichever the user picks; `web-quantise-flat` is the smallest.

## Before 2026-12-19 (summary of git history, 107 commits)
- Core library: Search / load_mini (time window + pad) / transfer, Water / Fall / Finger / Folk / Wiggle, CC, PhaseNet wrapper, config.toml-driven tasks in `data.py`.
- Borehole work: f-k up/down-going separation, Hole A leg stacking (`fold_legs`, `leg_shift`).
- Web viewer: synthetic mock-up → real-data export with cache (`web_day`), 56 ups.csv events + main shock, envelope / signed colors with scales, arrival picks + plane-wave fit, PNG save, split into ES modules (`a4354e4`).
- Docs: CLAUDE.md renamed to AGENTS.md, CLAUDE.md now points to it (`69d1cd6`).
