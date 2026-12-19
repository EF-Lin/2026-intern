# Architecture group B: CLI entry point, processing module, plot helpers, config, time ranges

- Status: done
- Feature: cli-tasks, proc-water-module, plot-shared-helpers, config-single-source, utils-time-range
- Updated: 2026-12-19
- Owner: free
- Author: Claude（Opus 5.5）, EFLin

## Goal
Findings B5–B9 of the 2026-12-19 review fixed without changing any task's numbers or figures (except where noted):
- B5: no `data.py`. Tasks live in `midas/tasks.py`, take the config dict, and run from `uv run midas <task> …`
  (also `python -m midas`). The hist scripts become tasks too. Check: every task's CLI call works; pytest covers the
  CLI parsing and a config-driven task.
- B6: `Water` (cut / process chain) moves out of `midas/plot/` into `midas/analysis/`.
- B7: the four plot classes share title / grid / save helpers; `plot_hist` no longer changes global matplotlib state.
  Check: PNGs rendered before and after are pixel-identical.
- B8: one source per setting: `[search] date` (Search has no hard-coded day; folder names give the date),
  `[processing] frequency`, web day = search day. Main shock: one setting, `[events] main` (see Open questions).
- B9: one time-range parser (`time_range`) for numpy and obspy users, fractional seconds allowed.

## Approach
- [x] Reference PNGs of every plot class with the current code (scratchpad), for the B7 pixel check.
- [x] B9 `midas/utils/convert.py` `time_range`.
- [x] B6 `midas/analysis/water.py`.
- [x] B7 `midas/plot/common.py`, plot_hist rc_context.
- [x] B8 config + Search date.
- [x] B5 `midas/tasks.py`, `midas/__main__.py`, `[project.scripts] midas`; delete data.py, plot_*_hist.py, empty __main__.py.
- [x] Docs (AGENTS.md, README, config comments), feature_list step commands, pytest, run tasks.

## Tried
- 2026-12-19: all of B5–B9 done in one session.
  - Regression check: commit 17df9f5 checked out in a temporary worktree; draw, fk, compareAB, updown, web_demo and the
    two histograms run with the old `data.py` and with `uv run midas …` in two scratch folders (data / asset linked by
    junctions): every PNG, CSV and web_demo .bin / meta.json byte-identical. mini_2_h5 (~8 GB) and pn (DAS_ML) not run.
  - Found while doing it: `midas draw fk` crashed with "Tcl_AsyncDelete: async handler deleted by the wrong thread":
    the threaded load_mini (perf-speedup) let gc delete the closed draw figure's Tk objects in a reader thread. Fixed
    in load_mini (gc.collect on the main thread, gc paused while reading), not by changing the backend (user keeps it).
  - plot_hist: sns.set_theme replaced by an rc_context with the same values; hist PNG pixel-identical, later figures
    no longer inherit its style.
  - A task without a docstring crashed `--help` (empty first line); fixed, covered by tests/test_cli.py.

## Open questions
- (answered 2026-12-19) Main shock time: user chose 15:47:32 in `[events] main` only; web / hist match the nearest
  time within ±5 s (`near_time`), so fk / updown windows did not move.
