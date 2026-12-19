"""
MiDAS processing tasks. Each task takes the config dict (config.toml) and is run from the command line:

    uv run midas <task> [<task> ...] [--config config.toml] [--folder data/<YYYYMMDD>] [--date YYYY-MM-DD]

`uv run midas --help` lists the tasks. Outputs (image/, picks/, web/data/) are relative to the working directory.
"""

import logging
from pathlib import Path
from typing import Callable

import numpy as np
from tqdm import tqdm

from midas.analysis import CC, Water, fold_legs, leg_shift, separate_updown
from midas.door import Search, load_csv, load_h5, load_mini, save, transfer
from midas.plot import Fall, Finger, Folk, Wiggle
from midas.utils import dicts2csv, near_time, timer

logger = logging.getLogger(__name__)

TASKS: dict[str, Callable[[dict], None]] = {}


def task(func: Callable[[dict], None]) -> Callable[[dict], None]:
    """Register a task under its function name (timed by @timer)."""
    TASKS[func.__name__] = timer(func)
    return TASKS[func.__name__]


def search(cfg: dict) -> Search:
    """The [search] folder; its day comes from [search] date or else from the YYYYMMDD folder name."""
    s = cfg["search"]
    return Search(folder=s["folder"], filename=s.get("filename"), date=s.get("date"))


def _segment(cfg: dict, name: str) -> tuple[int, int]:
    seg = cfg["segments"][name]
    return seg["station"], seg["n"]


def _band(cfg: dict) -> tuple[float, float]:
    return tuple(cfg["processing"]["frequency"])


@task
def draw(cfg: dict) -> None:
    """One channel, whole day; wave ±10 s around each [events] main → image/<time>_wave_plot.png."""
    c = cfg["draw"]
    fi = Finger(load_mini(search(cfg).find(c["station"]))).process(frequency=_band(cfg))
    for i in tqdm(cfg["events"]["main"], desc="Generating Img"):
        fi.set_time_range(i).focus_save(figsize=tuple(c["figsize"]))


@task
def mini_2_h5(cfg: dict) -> None:
    """[mini_2_h5] segment, whole day → Water.process → <events.main[0]>.h5 (dasdae)."""
    c = cfg["mini_2_h5"]
    st = load_mini(search(cfg).multi_find(*_segment(cfg, c["segment"])))
    pa, _ = transfer(st, start=c["start"])
    save(Water(pa=pa).process(frequency=_band(cfg)).pa, name=cfg["events"]["main"][0])


@task
def pn(cfg: dict) -> None:
    """PhaseNet-DAS picks on [pn] h5 (needs DAS_ML) → picks/picks.csv."""
    from midas.analysis import Phase

    path = Phase().run_patch(load_h5(cfg["pn"]["h5"])).save()
    logger.info("picks -> %s", path)


@task
def fk(cfg: dict) -> None:
    """f-k spectrum of the [fk] segment around each [events] main → image/<a>_to_<b>_fk_plot_<time>.png."""
    c = cfg["fk"]
    files = search(cfg).multi_find(*_segment(cfg, c["segment"]))
    for i in tqdm(cfg["events"]["main"], desc="Generating Img"):
        # 只讀事件前後 cut + pad 秒；pad 吸收 taper / 濾波的邊界效應，處理後再切回 ±cut 秒
        patch, stations = transfer(load_mini(files, (i, c["cut"]), pad=c["pad"]), start=c["start"])
        name = f"{stations[0]}_to_{stations[1]}_fk_plot_{i.replace(':', '')}"
        wa = Water(pa=patch).process(frequency=_band(cfg)).cut((np.datetime64(i), c["cut"]))
        folk = Folk(wa.pa)
        folk.set_plot().fk_save(filename=name)
        logger.info("%s f-k peak: %s", i, folk.info)


@task
def compareAB(cfg: dict) -> None:
    """Cross-correlation of two channels at each Time of [events] fk_csv → [compareAB] output CSV."""
    c = cfg["compareAB"]
    rows = load_csv(cfg["events"]["fk_csv"])
    se = search(cfg)
    # 同一組測站要切很多個時間點，整天讀一次留在記憶體重複切，比每個事件重讀檔案快
    pa1, _ = transfer(load_mini(se.find(c["station_a"])), start=c["start"])
    pa2, _ = transfer(load_mini(se.find(c["station_b"])), start=c["start"])
    for row in tqdm(rows):
        t = np.datetime64(row["Time"])
        # 多切 pad 秒再濾波，最後切回 ±cut 秒：濾波的邊界效應落在窗外（先切再濾會改變 lag）
        wa1, wa2 = (Water(p).cut((t, c["cut"] + c["pad"])).process(frequency=_band(cfg)).cut((t, c["cut"])) for p in (pa1, pa2))
        ret = CC(wa1.pa.data, [wa2.pa.data]).calculate().pick()
        logger.info("%s CC: %s", row["Time"], ret)
        row["correlation_AB"] = float(ret[0]["correlation"])
        row["lags_AB"] = int(ret[0]["lags"])
    dicts2csv(rows, filename=c["output"])


def _stack_legs(cfg: dict, patch, stations: tuple[str, str], event: str, c: dict):
    """
    U 型光纖：把往上段（c["up_segment"]，第一個通道 = 底部轉折點）反轉、對到往下段的深度後平均，提高 S/N。
    先在 c["shift_window"] 內以互相關估計最佳通道位移（只印出來參考），實際使用 c["leg_offset"]。
    """
    up_files = search(cfg).multi_find(*_segment(cfg, c["up_segment"]))
    up, up_stations = transfer(load_mini(up_files, (event, c["cut"]), pad=c["pad"]), spacing=c["spacing"])
    if c.get("shift_window"):
        t0 = np.datetime64(event)
        win = tuple(t0 + np.timedelta64(int(s * 1e3), "ms") for s in c["shift_window"])
        a, b = (Water(pa=p).process(frequency=_band(cfg)).pa.select(time=win) for p in (patch, up))
        best, shifts, cc = leg_shift(a, b, max_shift=c.get("max_shift", 10))
        zero = cc[np.argmin(np.abs(shifts))]
        logger.info("%s leg shift: best %+.0f ch (cc=%.3f), 0 ch cc=%.3f, using %s", event, best, np.nanmax(cc), zero, c.get("leg_offset", 0))
    return fold_legs(patch, up, offset=c.get("leg_offset", 0)), (stations[0], up_stations[1])


@task
def updown(cfg: dict) -> None:
    """f-k up / down-going split of an [updown] borehole leg → image/<a>_to_<b>_updown_<time>.png (+ wiggle, f-k)."""
    c = cfg["updown"]
    files = search(cfg).multi_find(*_segment(cfg, c["segment"]))
    events = [row["Time"] for row in load_csv(c["csv"])] if c.get("csv") else cfg["events"]["main"]

    for i in tqdm(events, desc="Generating Img"):
        # 多讀 pad 秒，在整段資料上做濾波與 f-k 上下行波分離，最後才切回 ±cut 秒，邊界效應落在圖外
        patch, stations = transfer(load_mini(files, (i, c["cut"]), pad=c["pad"]), spacing=c["spacing"], start=c["start"])
        if c.get("stack_legs"):
            patch, stations = _stack_legs(cfg, patch, stations, i, c)
        full = Water(pa=patch).process(frequency=_band(cfg)).pa
        masks = {"v_min": c.get("v_min"), "v_max": c.get("v_max"), "v_taper": c.get("v_taper"), "taper": c.get("taper", 0.2)}
        up, down = separate_updown(full, **masks)
        r = (np.datetime64(i), c["cut"])
        wa = Water(full).cut(r)
        up, down = Water(up).cut(r).pa, Water(down).cut(r).pa

        # 三張圖共用原始資料的色階，才能直接比較振幅
        vmax = float(np.percentile(np.abs(wa.pa.data), c["scale"] * 100))
        tag = f"{stations[0]}_to_{stations[1]}"
        stamp = i.replace(":", "")
        titles = [f"{i.replace('T', ' ')} {c.get('label', c['segment'])} {name}" for name in ("Raw", "Up-going", "Down-going")]
        Fall([wa.pa, up, down]).set_plot(figsize=tuple(c["figsize"]), title=titles, scale=(-vmax, vmax), yname="Depth (m)").waterfall_save(filename=f"{tag}_updown_{stamp}")
        if c.get("wiggle"):
            w = c["wiggle"]
            t0 = np.datetime64(i)
            win = (t0 + np.timedelta64(int(w["window"][0] * 1e3), "ms"), t0 + np.timedelta64(int(w["window"][1] * 1e3), "ms"))
            Wiggle([p.select(time=win) for p in (wa.pa, up, down)]).set_plot(
                figsize=tuple(w["figsize"]),
                title=titles,
                color=w["color"],
                every=w["every"],
                gain=w["gain"],
                per_trace=w["per_trace"],
                t0=t0,
                xname=f"Time after {i.replace('T', ' ')} (s)",
            ).wiggle_save(filename=f"{tag}_wiggle_{stamp}")
        if c.get("fk"):
            # 在 f-k 圖上畫出遮罩的速度邊界
            lines = {f"{key} = {masks[key]:g} m/s": masks[key] for key in ("v_min", "v_max") if masks[key]}
            Folk([wa.pa, up, down]).set_plot(title=[f"{name} f-k" for name in ("Raw", "Up-going", "Down-going")], v_lines=lines).fk_save(filename=f"{tag}_updown_fk_{stamp}")


def _hist(cfg: dict, col: str) -> None:
    import pandas as pd

    from midas.plot import plot_hist

    h = cfg["hist"]
    plot_hist(pd.read_csv(h["csv"]), col, highlight_time=cfg["events"]["main"][0], **h[col])  # main shock = [events] main


@task
def hist_lags(cfg: dict) -> None:
    """Histogram of lags_AB from [hist] csv → [hist.lags_AB] output."""
    _hist(cfg, "lags_AB")


@task
def hist_vap(cfg: dict) -> None:
    """Histogram of v_ap from [hist] csv → [hist.v_ap] output."""
    _hist(cfg, "v_ap")


def _web_info(cfg: dict, origin: tuple[float, float], demo: bool) -> dict:
    c = cfg["web"]
    return dict(
        demo=demo,
        every=c["every"],
        origin=dict(lat=origin[0], lon=origin[1]),
        filter=dict(type="bandpass", frequency=list(_band(cfg))),
        units="counts",
        counts_to_strain_rate=c.get("counts_to_strain_rate") or None,
        timezone=dict(label="UTC+8", offset_hours=8),
    )


def label_main_shock(events: list[dict], main: str) -> None:
    """
    Mark the event nearest to `main` ([events] main) within ±MAIN_TOL s as "main shock" (drawn orange on the page).
    Tables list the same quake a few seconds apart (ups.csv: 15:47:28, [events] main: 15:47:32).
    """
    near = np.flatnonzero(near_time([ev["time"] for ev in events], main)) if events else []
    if len(near):
        t = np.datetime64(main)
        events[min(near, key=lambda k: abs(np.datetime64(events[k]["time"]) - t))]["label"] = "main shock"


def _arrivals(c: dict) -> dict | None:
    a = c.get("arrivals", {})
    return None if a.get("skip") else {k: v for k, v in a.items() if k != "skip"}


@task
def web_demo(cfg: dict) -> None:
    """Synthetic day (no MiniSEED) in the web-viewer format → web/data/demo/."""
    from midas.web import build_stations, fiber_lines, load_sections, make_demo, write_day

    c, d = cfg["web"], cfg["web"]["demo"]
    sections, origin = load_sections(c["geometry"], leg_offset=c["leg_offset"])
    stations = build_stations(sections, c["every"], set(range(d["channels"][0], d["channels"][1] + 1)))
    log_rms, events = make_demo(stations, d["start"], d["events"], fs=c["event_fs"], half=d.get("event_half", c["event_half"]), seed=d["seed"])
    folder = write_day(
        c["out"], d["day"], d["start"], stations, fiber_lines(sections), log_rms, events, _web_info(cfg, origin, demo=True),
        arrivals=_arrivals(c), clip_window=tuple(c["event_clip"]),
    )
    logger.info("%d stations -> %s", len(stations), folder)


@task
def web_day(cfg: dict) -> None:
    """
    The [search] day of MiniSEED → web/data/<YYYYMMDD>/ (cached in [web] cache/<YYYYMMDD>/).

    The day is the search date. The slow part (read + filter) is cached: the first run reads every channel, later
    runs only what changed.
    """
    from midas.web import build_stations, fiber_lines, load_sections, write_day
    from midas.web.cache import DayCache
    from midas.web.real import build_day

    c = cfg["web"]
    se = search(cfg)
    day, start = se.date.strftime("%Y%m%d"), f"{se.date.isoformat()}T00:00:00"
    sections, origin = load_sections(c["geometry"], leg_offset=c["leg_offset"])
    every = build_stations(sections, c["every"])
    paths = {ch: se.path(ch) for st in every for ch in st["channels"]}
    paths = {ch: p for ch, p in paths.items() if Path(p).is_file()}
    stations = build_stations(sections, c["every"], set(paths))
    times = list(c["events"]) + ([row["Time"] for row in load_csv(c["events_csv"])] if c.get("events_csv") else [])
    times = sorted(set(times), key=np.datetime64)  # time order (E1, E2, … on the page)
    logger.info("%s: %d events", day, len(times))
    band = list(_band(cfg))
    cache = DayCache(Path(c["cache"]) / day, day_start=start, frequency=band, stations=stations, channels=paths, half=c["event_half"]) if c.get("cache") else None
    log_rms, events = build_day(paths, stations, start, band, times, c["event_half"], c["event_fs"], workers=c.get("workers", 0), cache=cache)
    label_main_shock(events, cfg["events"]["main"][0])
    info = _web_info(cfg, origin, demo=False)
    folder = write_day(c["out"], day, start, stations, fiber_lines(sections), log_rms, events, info, arrivals=_arrivals(c), clip_window=tuple(c["event_clip"]))
    logger.info("%d channels, %d stations -> %s", len(paths), len(stations), folder)
