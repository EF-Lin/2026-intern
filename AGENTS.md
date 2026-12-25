# AGENTS.md

## Where things go
Everything about this project is in the main folder (the first line of `git worktree list`, branch `master`). Do not start a second research folder or paper folder anywhere else.
- **Research** (plan, report, scripts, results, figures): `research/<YYYY-MM-DD-topic>/`, one folder per question. Read `research/README.md` first; a new study starts with its `plan.md`.
- **Papers and paper notes**: `research/papers/`, through the `paper-library` skill.
- **Documents about the website**: `docs/` (local only): `web_technical_manual.md` for its users, `fiber-viewer-integration.md` = proposal to Charlie for the daily run (draft).
- **Plans for the code**: `plans/`. **Raw data** (`data/`, `asset/`): read only.
- Research needs no branch: work in the main folder on `master` and write only in your own study folder, so several sessions can run at the same time. Open a branch only to change `midas/`, `web/` or other tracked code, merge it back soon and delete it.
- In another worktree `research/` does not exist: read and write it in the main folder, never create one there.

## Session workflow
`progress.md`, `feature_list.json` and `plans/` carry state between sessions. In a session that changes code or works on a feature / plan, read them before work and update them before ending; questions, explanations and docs-only edits leave them unchanged.
- Start, only when the session will change code or work on a feature / plan: `bash init.sh` (uv sync, pytest, `ruff check`, `node --check` of `web/js/`, local data present, open features and plans, git status; ~10 s, starts no server, writes nothing in the repo). Then read the top entry of `progress.md` and the `passes: false` entries of `feature_list.json`. If init.sh fails, fix or report that first.
  Skip it for questions, explanations and docs-only edits; run it anyway when the user asks or the last `progress.md` entry reports a failure.
- `feature_list.json`: one entry per feature or known defect (`id`, `category`, `description`, `steps`, `needs`, `passes`, `verified`, `notes`, optional `plan`).
  - Set `passes: true` (and `verified` to today's date) only after running that entry's `steps` this session. Tests count only where `steps` say so; viewer features need a browser check.
  - Change only `passes`, `verified`, `notes` and `plan`. Never delete an entry or reword `description` / `steps` without the user's OK.
  - New work: add an entry with `passes: false` first. Work on one entry at a time.
  - A regression flips `passes` back to `false` with a note.
- `progress.md`: newest session first; date, what changed (commit hashes), test status, open entries, next step. A few lines, no duplication of AGENTS.md or commit messages.
- `plans/`: plans for the code (research plans are `research/<study>/plan.md`, same rules, header as TOML). One Markdown file per plan, `plans/YYYY-MM-DD-<slug>.md`, copied from `plans/TEMPLATE.md` (header: Status `draft` / `active` / `done` / `abandoned`, Feature id, Updated, Owner, Author (who wrote it: a person, or the model and the person); then Goal, Approach, Tried, Open questions).
  - Write a plan before multi-session or exploratory work; small fixes need none. Link it from the feature entry (`"plan": "plans/…md"`).
  - Before changing a plan someone else owns, read it whole; update `Updated` and `Owner`, add to `Tried` (newest first) instead of rewriting history, and keep failed attempts with the reason.
  - Never delete a plan: set Status to `done` or `abandoned` with a one-line reason. Plans are committed (other worktrees and sessions read them), with the user's OK like any commit.
  - `progress.md` only names which plan moved; the details live in the plan.
- End of a session that changed code or worked on a feature / plan: update `progress.md` and `feature_list.json` (and any plan you worked on), leave `uv run pytest` passing (or say why not in `progress.md`). Committing still needs the user's OK.

## Project map
DAS (MiDAS fiber) processing: MiniSEED → dascore `Patch` (dims `depth`, `time`) → filter / analyze → figures & CSV.
Read this instead of scanning the tree; open a file only when the task touches it.

| Path | What lives there |
|------|------------------|
| `config.toml` | All task parameters: `[search]` data folder (its `YYYYMMDD` name gives the day; `date` only for other names), `[processing] frequency` (the one band for every task), `[events]` times, `[segments]` fiber legs `{station, n}`, one table per task (`[fk]`, `[updown]`, `[compareAB]`, `[hist]`, `[web]` …). Loaded by `midas.utils.load_config`. |
| `midas/tasks.py`, `midas/__main__.py` | The tasks (one function per task, each takes the config dict, registered in `TASKS`) and the `midas` command line (see "Usage"). Tasks build their `Search` when they run, so tasks that read no MiniSEED run without `data/`. |
| `example.py` | Library usage example: main shock on hole A, step by step (needs `data/20260708`; `uv run python example.py`). |
| `midas/door/` | I/O. `search.py`: `Search` maps channel numbers → file paths (`find`, `multi_find`; `DEFAULT_FILENAME` / `ARCHIVE_FILENAME`). `load.py`: `load_mini` (optional time window + `pad`), `load_h5`, `load_csv`. `transform.py`: `transfer` (obspy `Stream` → `Patch`, depth = `start + Δch·spacing`), `to_array` (`Stream` → arrays `data`, `gap`; channels may have gaps or different lengths), `save` (→ `.h5`). |
| `midas/plot/` | Figures; each class wraps a `Patch` (or list of patches for side-by-side panels) and has `set_plot()` + `*_save()`. `common.py`: `titles`, `grid`, `save_figure` (shared by the classes). `waterfall.py`: `Fall` (waterfall of a Patch), `section` (one depth-time panel from a plain array on an existing axes; layouts of study figures stay in `research/`). `finger.py`: `Finger` (single-channel wave). `folks.py`: `Folk` (f-k). `wiggle.py`: `Wiggle`. `hist.py`: `plot_hist` (its seaborn style stays inside the call). |
| `midas/analysis/` | `filter.py`: `bandpass` (the one zero-phase 4-corner Butterworth; `Water.process`, `Finger.process` and the web export all use it), `bridge` (instrument pulse → straight line, before filtering). `water.py`: `Water` (cut / process chain on a Patch). `cross.py`: `CC` cross-correlation (`calculate().pick()`). `updown.py`: `separate_updown` (f-k up/down-going split of the whole wavefield). `beam.py`: `depth_delay`, `align`, `semblance` (line up the channels for one speed and direction; mean over channels = beam). `fold.py`: `fold_legs`, `leg_shift`, `mirror_depth` (stack the two legs of a U-shaped borehole fiber). `phasenet.py`: `Phase` (PhaseNet-DAS via external `DAS_ML`, lazy import). |
| `midas/source/` | Earthquake source. `mechanism.py`: double couples (`moment_tensor`, `radiation`, `frame`, `kagan`, `nodal_planes`, `principal_axes`); x north, y east, z down, degrees, take-off from straight down. |
| `midas/utils/` | `config.py` (`load_config`), `cpus.py` (`usable_cpus`: 3/4 of the CPUs, used by `load_mini` threads and `web_day` workers), `folder.py` (`mkdir`, `check_file` — never overwrites, appends ` (1)`), `convert.py` (`time_range`, `to_datetime64`, `to_utc`: the one time parser), `spans.py` (`clear`, `blank`: leave out time spans given in seconds), `figtools.py`, `saving.py` (`dicts2csv`), `timing.py` (`@timer`, logs run time), `log.py` (`start_log(level=INFO, filename=None)`; only entry points call it, modules use `logging.getLogger(__name__)`, no `print`). |
| `midas/web/` | Web viewer data export (see "Web viewer" below). `geometry.py`: `load_sections`, `build_stations`, `fiber_lines` (fiber route from `asset/fiber_geometry.csv`). `real.py`: `build_day` (MiniSEED → station RMS + event windows, parallel). `cache.py`: `DayCache`. `arrivals.py`: `event_arrivals` (picks + plane-wave fit). `store.py`: `write_day` (→ `web/data/<day>/`). `demo.py`: `make_demo` (synthetic day). |
| `web/` | Static site, no build step: `index.html`, `style.css`, `js/` ES modules (Three.js from CDN): `main.js` (entry: controls, resize, main loop), `state.js` (`S`, `EV`, `$`, `fmt`, `activeEvent`; the only shared mutable state), `colors.js` (colormaps, RMS / envelope / signed values, `stationRGB`), `load.js` (fetch day files, `setT`), `scene3d.js` (3D scene, picking, arrow), `shot.js` (save PNG), `panels.js` (colorbar, arrival text, station panel), `timeline.js` (timeline + day waterfall), `eventview.js` (event zoom waterfall + event bar). Reads only `web/data/<day>/`. |
| `tests/` | pytest, mirrors `midas/` (`tests/door/test_search.py` local-data cases skip without `data/20260708`; `tests/plot/` saves figures to tmp folders, `tests/conftest.py` sets the Agg backend; `tests/web/` covers the export). Run `uv run pytest`; lint with `uv run ruff check .` (kept clean, `init.sh` runs it). |
| `feature_list.json`, `progress.md`, `init.sh`, `plans/` | Session state, start check and plan documents (see "Session workflow"). |

Gitignored, local-only:
- `data/<YYYYMMDD>/` MiniSEED (one file per channel); `data/*.h5`.
- `asset/` station metadata at the top level: `MiDAS metadata-20260210.csv` (channel ↔ fiber section / depth, see below), `MiDAS metadata - CHT.csv` (surface cable route CHT000–CHT010: lat/lon, cumulative distance, OTDR loss, splice dates), `MiDAS fiber cable.kmz` (cable route for Google Earth).
- `asset/<YYYYMMDD>/` per-event-day tables, e.g. `asset/20260708/`: `ups.csv` (f-k event list), `78.csv` / `7.8.xlsx` (event times), `peaks_20260708.txt`, `picks.csv`, `data.csv`.
- `research/` one folder per research question (`YYYY-MM-DD-<topic>/`: `plan.md`, `report.md`, `criteria.md`, `scripts/`, `results/`, `figures/`, `checks/`, `reviews/`), plus `logs/`, `midas-info/`, `cache/`; start at `research/README.md`. `midas/` is the reusable library, `research/` only tests, plots and calls it: use a `midas/` function when one exists. New reports and logs go there with a TOML block on top, named by the rules in that README, never elsewhere in the repo and never `git add -f`; then run `uv run python research/index.py` (updates the overview, checks metadata, links and frozen files). It has its own local git without a remote (text and code only, commits need the user's OK). Back it up before new research starts.
- `image/` (figures + `data.csv`), `picks/`, `*.pth`, `t.py`.
- `asset/fiber_geometry.csv` (fiber route + channel anchors for the web viewer, built from the KMZ; hand-editable).
- `web/data/<day>/` (site data, ~86 MB for 0708) and `web/cache/<day>/` (export cache, ~250 MB).
Outputs go to `image/` (figures) and `picks/` (PhaseNet) relative to the working directory, and `config.toml` is read from there too, so run `midas` from the repo root.

## Shared paper library
Papers and paper notes live in `research/papers/`; use the `paper-library` skill to read and write them (note format, who may edit what). Keep no copies in a study folder; scripts and figures stay in the study.
- Before starting a research question, choosing a method or citing a paper: read its `index.md`, then the related notes. Cite papers by note name, e.g. `Lin et al., 2025`.
- A note has one section per study (headed `## 分支：<name>`; use the topic of the study folder as the name, older ones carry a branch name). Write to it without being asked when you:
  - read a paper: write its note, or add your study's section to the existing note;
  - get a result that supports or contradicts a paper: update your study's section;
  - disagree with another study's section: leave a comment in `discussion/`, do not edit it;
  - need a paper the library lacks: add it to `wanted-papers.md`.
- At the end of the session, tell the user which notes you changed.

## Usage
Run from the repo root (outputs and `config.toml` are relative paths): `uv run midas <task> [<task> ...]`
(also `uv run python -m midas …`). `uv run midas --help` lists the tasks. Options: `--config path`, `--folder data/<YYYYMMDD>`
(another day: the folder name gives the date, the config's `date` is ignored), `--date YYYY-MM-DD`, `--log file`, `-v`.
From Python: `from midas.tasks import TASKS; TASKS["fk"](load_config())` (call `start_log()` first to see INFO lines).

| Task (`midas/tasks.py`) | Config | Does | Output |
|---|---|---|---|
| `draw` | `[draw]` | 1 channel, whole day, wave ±10 s around each `events.main` | `image/<time>_wave_plot.png` |
| `mini_2_h5` | `[mini_2_h5]` | segment whole day → `Water.process` → dasdae `.h5` | `<events.main[0]>.h5` in cwd (`:` dropped) |
| `pn` | `[pn] h5` | PhaseNet-DAS (needs `DAS_ML`) | `picks/picks.csv` |
| `fk` | `[fk]` | per `events.main`: read ±cut+pad, process, cut, f-k | `image/<a>_to_<b>_fk_plot_<time>.png` |
| `compareAB` | `[compareAB]`, `events.fk_csv` | CC of two channels at each `Time` of `fk_csv` (cut ±(cut + pad), process, cut ±cut) | `image/data.csv` (+ `correlation_AB`, `lags_AB` in samples) |
| `updown` | `[updown]`, `[updown.wiggle]` | f-k up/down split on a borehole leg; `stack_legs` folds the U fiber; `csv` empty = `events.main` | `image/<a>_to_<b>_updown_<time>.png` (+ `_wiggle_`, `_updown_fk_`) |
| `hist_lags` / `hist_vap` | `[hist]`, `[hist.lags_AB]` / `[hist.v_ap]` | histogram of `[hist] csv` column `lags_AB` / `v_ap` | `[hist.*] output` |
| `web_day` / `web_demo` | `[web]` … | see "Web viewer" | `web/data/<YYYYMMDD>/`, `web/data/demo/` |

Every task filters with `[processing] frequency`. Saves never overwrite: an existing name becomes `name (1).png`. Messages go through `logging`; the `midas` command calls `start_log()` (`--log file` also appends to a file).

Library chain (signatures with defaults; open the file only to change them):
```python
se = Search(folder="data/20260708", filename=None, date=None, year=None, julday=None)  # day: date= | year+julday | YYYYMMDD folder name, else ValueError; filename=ARCHIVE_FILENAME on the server
se.find(ch) -> path (must exist);  se.path(ch) -> path (may not exist);  se.multi_find(ch, n) -> paths of ch … ch+n-1;  se.date
st = load_mini(paths, time=None, pad=0.0)            # obspy Stream; time = (t, ±s) | (t0, t1), skips records outside
pa, (first, last) = transfer(st, spacing=4.0, start=0.0)  # Patch dims (depth, time); trims st in place
data, gap = to_array(st, time=None)                   # (channel, sample), 0 and gap=True where there is no data; window ends included
Water(pa).process(taper=0.01, frequency=(1, 20)).cut((t, s)).pa   # demean, detrend, taper, bandpass
Fall(pa | [pa, ...]).set_plot(figsize=(24, 6), title=, scale=0.95 | (lo, hi), yname="depth").waterfall_save(filename=)  # also .gif()
section(ax, data, t, depth, limit=5)                   # data (channel, sample); t any even numbers, e.g. seconds after an event
Folk(pa | [...]).set_plot(v_lines={"label": v}).fk_save(filename=)  # .info = list, one dict per panel: `v_ap`, `peak_f`, `peak_k`
Wiggle([...]).set_plot(every=4, gain=, per_trace=, color=, t0=).wiggle_save(filename=)
Finger(st).process().set_time_range(t, d=10).focus_save()           # single-channel traces (obspy)
x = bridge(data, sample, before=2, after=2)            # new array; samples sample-before … sample+after replaced
delay = depth_delay(depth, slowness)                    # s/m; up-going, seconds after the deepest channel; -delay = down-going
aligned = align(data, delay, fs, wrap=False);  semblance(aligned, window) -> 0..1 per sample;  aligned.mean(0) = beam
clear(times, spans, before, after) -> bool per time;  blank(data, spans, fs, t0=0) -> copy, 0 inside the spans; spans = [(start, end), ...] s
kagan(frame(m1), frame(m2)) -> degrees;  m = moment_tensor(strike, dip, rake);  p, sv, sh = radiation(m, azimuth, takeoff)
up, down = separate_updown(pa, v_min=None, v_max=None, v_taper=10000, taper=0.2)
CC(a, [b, ...]).calculate().pick(dt=None) -> [{"correlation", "lags"[, "lag_seconds"]}]
fold_legs(down, up, offset=0);  leg_shift(down, up, max_shift=10) -> (best, shifts, cc)
save(pa, name) -> <name>.h5;  load_h5(path);  load_csv(path) -> list[dict];  dicts2csv(rows, filename=)
```
- Times are UTC strings (`2026-07-08T15:47:32`, `2026/07/08 15:47:32` and `20260708 15:47:32` also work), datetime64 or UTCDateTime. `(t, s)` = ±s seconds (fractional ok), `(t0, t1)` = range; all parsed by `midas.utils.time_range`.
- Event-window recipe: `load_mini(files, (t, cut), pad=30)` → `transfer` → `process()` → `cut((t, cut))`, so filter edges fall outside the window. When one channel set is cut at many times (compareAB), read the whole day once instead.
- `*_save` writes to `image/` by default; `set_plot` takes a list of patches for side-by-side panels.

## MiDAS data facts
Data files are gitignored; these facts save re-reading them.

- One MiniSEED file per DAS channel, covering a full day (STEIM2, 512-byte records).
- Sampling rate 100 Hz (delta 0.01 s, 8,640,000 samples per day).
- File name: `TW.{num:05d}..S.D.{year}.{julday}` (see `DEFAULT_FILENAME` / `ARCHIVE_FILENAME` in `midas/door/search.py`).

### Borehole channels
Source: `asset/MiDAS metadata-20260210.csv`. The fiber goes down each hole and back up, so each hole appears twice.

| Hole | Depth | Downward leg (ch) | Bottom (ch) | Upward leg (ch) | Spacing |
|------|-------|-------------------|-------------|-----------------|---------|
| A    | 700 m | 1208–1378         | 1378        | 1378–1548       | ≈ 4.09 m (695 m / 170 ch) |
| B    | 500 m | 650–772           | 772         | 772–894         | ≈ 4.07 m (497 m / 122 ch) |

- `config.toml` segments `A = {1208, 171}` and `B = {650, 123}` are the downward legs (n = number of channels, bottom included).
- `transfer()` defaults to 4 m spacing; pass `spacing=` for exact depths.
- Up-/down-going wave work only makes sense on these borehole legs. On an upward leg the depth axis is reversed.

## Web viewer
Static site showing one day of MiDAS on the 3D fiber route (holes going down), colored by amplitude, with a timeline,
a day waterfall and an event zoom waterfall. Design decisions are settled; ask before changing them:
plain black/white UI with only the data colored (seismic colormap), labelled units (counts), times shown in UTC+8
(files stay UTC), 1–20 Hz bandpass like `Water.process`, 5 channels per station (max RMS).

Run:
- Export a day: `uv run midas web_day` (another day: `uv run midas web_day --folder data/20260728`; the output folder is the search date). Settings in `[web]`, `[web.arrivals]`, band in `[processing]`.
- Serve: `uv run python -m http.server 8765 -d web` → `http://localhost:8765/?day=20260708` (`.claude/launch.json` "web"). `?day=demo` = synthetic data from `uv run midas web_demo`.

Export (`web_day`):
- Slow part (read + filter every channel file) is cached in `web/cache/<day>/`: float16 log10 station RMS + compressed float32 100 Hz event windows. First run for 0708 (1524 channels, 6 workers): estimated ~1.5 min, not measured (`[web] workers = 0` = auto: 3/4 of the CPUs (`midas/utils/cpus.py` `CPU_SHARE`), fewer if memory is short); later runs ~10 s; a new event ~25 s (reads only its window ± 30 s pad). The cache drops itself when the band, station grouping, available channels or day change, and drops only the event windows when `event_half` changes. Always go through the cache.
- Events = `[web] events` + `events_csv` (0708: the 56 events of `asset/20260708/ups.csv`), ±`event_half` = 15 s. The main shock is `[events] main` (15:47:32 UTC, the only place it is set); the nearest event within ±5 s (`midas.utils.near_time`, `MAIN_TOL`) is drawn orange (0708: the ups.csv event at 15:47:28). `hist_*` highlights its row the same way.
- First-arrival picks + plane-wave fit (`[web.arrivals]`, `midas/web/arrivals.py`) run on the 100 Hz traces; the site stores 50 Hz int16. Changing them needs no MiniSEED read.
  - `search` = [-5, 15] s around the event time keeps the coarse onset off the zero-moveout instrument spike on the whole fiber at 15:47:20 UTC (0708 main shock); the spike itself stays in the data.
  - `exact_only`: only stations holding a surveyed anchor channel (`anchor` in `meta.json`: rows of `fiber_geometry.csv` with a channel, approx sections excluded) enter the direction fit, at the true position ± `exact_sigma`. Other stations are picked but not fitted.
  - `vertical_from_holes`: two steps. `fit_vertical` gets the vertical slowness q from all hole stations, then the anchors minus q·depth give back-azimuth and apparent velocity; incidence = atan(horizontal slowness / q), "from vertical". If q ≤ 0 or there are fewer than 6 hole picks, only the surface anchors are fitted, horizontally, without q or incidence.
  - The direction is still not reliable: the anchors are 5 nearly collinear (NNW–SSE) places and surface picks scatter by hundreds of ms. The 0708 main shock gives 229° ± 71° (catalogue 232°) from 7 stations at only 3 places, so its small residual says nothing about the quality.

Site files (`web/data/<day>/`, little-endian, time-major (time, station)): `meta.json` (stations, fiber lines, events with `scale`, `vmax`, `section_clip`, `arrivals`, `label`), `overview.bin` uint8 (1440, n_st) per-minute max, `rms_HH.bin` uint8 (3600, n_st) log10 1 s RMS (0 = no data), `event_K.bin` int16 (n, n_st), value × `scale[st]` / 32767 = counts. `web/data/index.json` lists the days.

Page notes: the settings panel holds the event color (envelope / signed), each with its own scale choice right under it (no "scale" label) (envelope: SNR dB vs each station's pre-origin noise, or counts; signed: all stations or per section, which drives both the 3D colors and the event waterfall), one "gain" for both, and "arrival times" (greyed out outside events with picks; shows only the picks used by the fit, relative to the earliest of them, and draws the fitted anchors large). The 3D arrow points to the source, tilted by the incidence when there is one. UI wording says "scale", never "clip" (`clip_window` / `section_clip` stay as data field names). The event bar picks span, rows, height and which sections to show. "save PNG" (top-left of the 3D view) saves a 2× PNG whose 3D part is `SHOT_TALL` (1.5) × the screen height, with colorbar, units, UTC+8 time and event below. When editing `web/js/`, keep cross-module state on `S` / `EV` (an imported `let` cannot be reassigned by another module), check syntax with `node --check` on a `.mjs` copy of each file, bump the `?v=` on `style.css` / `js/main.js` in `index.html`, and reload with the cache bypassed (Ctrl+F5).
