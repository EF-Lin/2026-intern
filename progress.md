# Progress log

Newest session first. Each entry: date, what changed (commits), state of `feature_list.json`, what is next.
Keep entries short; details belong in commit messages and AGENTS.md.

## 2026-12-26: web viewer arrival direction (branch claude/midas-fiber-visualization-8fcd53)
- `[web.arrivals]` `search`, `exact_only`, `exact_sigma`, `vertical_from_holes`: pick search window, surveyed anchors only, two-step fit, surface-anchor fallback (AGENTS.md "Web viewer"). Viewer: 3D arrow with incidence, only used picks shown, fitted anchors large, "scale" labels removed. New tests in tests/web/test_arrivals.py, test_web.py.
- 0708: 20 events two-step with incidence, 16 surface anchors only, 20 without a direction. Entry `web-arrivals-two-step` added; `web-arrivals-direction` stays open (main shock 229° ± 71°, earliest used pick 15:47:27.4 UTC).
- State: `uv run pytest` 153 passed, 6 skipped; ruff clean; web_day re-run and viewer checked (no console errors). Next: more surveyed points off the NNW–SSE line (OTDR marks on CHT are a candidate).

## 2026-12-26: research folder reorganised, shared code moved into `midas/`
- `research/` now has one folder per research question with its own plan, report, scripts and results; overview and rules in `research/README.md`, table and checks by `research/index.py`. The four research plans moved there from `plans/`. Research entries of this file (2026-12-19 virtual station, 12-20 to 12-25) moved word for word to `research/logs/`; this file keeps the code and the website.
- Plan `2026-12-26-research-to-library.md`: stages 1 (move) and 2 (failed methods recorded in the weak-signals plan) done; documents renamed, README overview added. Stage 3 (shared functions into `midas/`): `midas.door.to_array`, `midas.analysis.bridge`, `midas/analysis/beam.py`, `midas.plot.section`, `midas/utils/spans.py` and `midas/source/mechanism.py` added with tests; the 3-D travel times (`vel.py`) stay in the study. Stage 4: 24 study programs now call `midas/`, output equal to the stored results (list and exceptions in the plan); hole-b-check waits for the user. 
- State: 177 passed, 6 skipped (194 passed in the main folder after the merge with the viewer branch); ruff clean; `midas/` changed only by these additions; nothing changed in `web/js/`. `research-to-library` passes. Local research git: `573e844`, `1797d89`. Next: back up `research/` before new research, then the user's three open questions. Open: `analysis-virtual-station`, `analysis-focal-mechanism`, `plot-finger-gif`, `task-phasenet`, `web-arrivals-direction` (midas-fiber-visualization branch), `web-quantise-flat`.
- `research/` and the paper library (`research/papers/`) now live in the main folder; research is done there on `master`, branches only for code (AGENTS.md "Where things go"). The direction experiment of the viewer branch is now `research/2026-12-03-hole-direction/` (see entry `web-arrivals-direction`). Merged into master as one commit; never push the branch `noise-filtering` itself (its old commits contain `paper/notes/`).

## 2026-12-19: architecture group C (review C10–C13)
- C10 `test-plot-coverage`: tests/plot/, tests/utils/test_figtools.py, tests/conftest.py (Agg); search tests → tests/door/ and use data/20260708 (they looked for data_100Hz and always skipped). C11 `lint-clean`: ruff dev dependency, `ruff check .` clean, init.sh runs it. C12 `example-runs`: example.py rewritten, runs. C13 `phase-save-path`: Phase.save returns the path. README `[search]` archive note fixed (date, not year/julday).
- State: `uv run pytest` 148 passed, 0 skipped; init.sh OK. Committed with group B as 03b2298 (+ c196d38: this log, plans/TEMPLATE.md / AGENTS.md `Author`). Pushed to origin/master 2026-12-20.
- Branch sync (checked 2026-12-20): `claude/midas-fiber-visualization-8fcd53`, `das-as-a-whole`, `noise-filtering` are at master (c196d38). `claude/fervent-colden-d37fe6` (no commits of its own) and its worktree were removed on 2026-12-20.

## 2026-12-19: architecture group B (plans/2026-12-19-structure-b.md, done)
- data.py, plot_*_hist.py and the empty __main__.py removed; tasks in `midas/tasks.py`, run as `uv run midas <task>` (`midas/__main__.py`, `[project.scripts]`). Water → `midas/analysis/water.py`; plot helpers `midas/plot/common.py`, plot_hist style scoped; `[search]` day from folder name / date, `[processing] frequency`, web day = search date; `midas.utils.time_range`. Outputs byte-identical to 17df9f5 (see plan). Commit 03b2298.
- Fixed on the way: Tk crash from threaded load_mini after a figure (perf-speedup regression).
- feature_list: step commands now `uv run midas …` (user asked to drop data.py); entries cli-tasks, proc-water-module, plot-shared-helpers, config-single-source, utils-time-range pass.
- Main shock: one setting `[events] main` = 15:47:32 (user's choice); `[web] main_shock`, `[hist] highlight_time` removed; web label / hist highlight use `near_time` (±5 s).
- State: `uv run pytest` 125 passed, 6 skipped at the end of B; group C followed in the same commit (entry above).

## 2026-12-19: architecture review, group A fixes
- Review findings A1–A4 (correctness), B5–B9 (structure), C10–C13 (quality) were given to the user in chat; A1–A3 fixed (commit 17df9f5):
  - `task-compareab-pad`: compareAB now cuts ±(cut + pad) → process → ±cut (`[compareAB] pad = 30`); 16 of 56 lags_AB changed. New result `image/data (1).csv` (old `image/data.csv` kept).
  - `proc-bandpass-shared`: `src/analysis/filter.py` `bandpass` used by Water / Finger / web; only Finger's output changes (was causal, 20 ms late).
  - `door-multi-find-count`: `multi_find(ch, n)` = n files; task segments got n + 1 (same channels).
  - `pkg-midas`: `src/` → `midas/` (git mv), all imports / docs updated, pyproject `[build-system]` + `packages.find include = ["midas*"]`, `.gitignore` packaging dirs; wheel verified. Older log entries and plans still say src/.
- Other branches (claude/fervent-colden-d37fe6, claude/midas-fiber-visualization-8fcd53, das-as-a-whole) must merge master and move their src/ changes to midas/ once this is committed.
- State: `uv run pytest` 112 passed, 6 skipped.

## 2026-12-19: speed-up (perf-speedup)
- `src/web/real.py` closed-form detrend + no-gap fast path (per channel 0.90 → 0.35 s); `src/web/arrivals.py` batched bootstrap / xcorr / neighbour stack (write_day 10.5 → 8.9 s); `load_mini` threads + `format="MSEED"` (165 files 1.9 → 0.55 s, fk 3.2 → 1.9 s). All outputs identical to the old code. `[web] workers = 0` now = automatic; both use `usable_cpus()` = 3/4 of the CPUs (6 here), leaving cores for others. Commit 17df9f5.
- State: `uv run pytest` 106 passed, 6 skipped; `perf-speedup` passes. Plan: `plans/2026-12-19-speedup.md` (active).
- User keeps figure size / dpi and the matplotlib backend as they are. Next: web_day full run not re-timed (no local cache).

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
