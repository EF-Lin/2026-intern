"""
Real MiDAS day → web-viewer arrays, one channel file at a time (a day file is ~35 MB as float32, the whole fiber
would not fit in memory at once).

Per channel: demean + linear detrend, cosine taper on the day's ends, 4-pole zero-phase Butterworth bandpass (the same
filter as `Water.process`), then
    - 1 s RMS of the filtered trace for the whole day (seconds touching a data gap → NaN),
    - the filtered 100 Hz trace in each event window (origin ± half seconds).
Per station (`every` channels): log10 of the max RMS of its channels; event waveform = its middle channel with data.
Results are cached per day (midas/web/cache.py), so later runs only compute what changed.
"""

import logging
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import obspy
from tqdm import tqdm

from midas.analysis.filter import bandpass
from midas.utils import usable_cpus

logger = logging.getLogger(__name__)

from .cache import DayCache
from .store import SECONDS_PER_DAY

FS = 100  # MiDAS sampling rate (Hz)


def _seconds(t: str, day_start: np.datetime64) -> float:
    return float((np.datetime64(t) - day_start) / np.timedelta64(1, "ms")) / 1e3


def _detrend(x: np.ndarray, ok: np.ndarray) -> np.ndarray | None:
    """
    In place: remove the least-squares line through the samples with data (x[ok]) and zero the others. Closed form
    instead of np.polyfit (which builds a Vandermonde matrix and calls lstsq: ~0.5 s for a day). Returns the indices
    with data, or None when there are no gaps (fast path, no masked copies).
    """
    if ok.all():
        t = np.arange(len(x), dtype=float)
        t -= (len(x) - 1) / 2
        x -= x.mean()
        x -= (t @ x) / (t @ t) * t
        return None
    idx = np.flatnonzero(ok)
    v = x[idx]
    t = idx - idx.mean()
    v -= v.mean()
    v -= (t @ v) / (t @ t) * t if len(idx) > 1 else 0.0
    x[:] = 0.0
    x[idx] = v
    return idx


def process_channel(path: str, day_start: str, frequency: tuple[float, float], windows: list[tuple[float, float]], taper: float = 10.0):
    """
    Returns (rms, waves): rms (86400,) float32 with NaN where data are missing; waves = one float32 array per window
    (start s after day_start, length s), NaN where missing. Missing file → (None, None).
    """
    if not Path(path).is_file():
        return None, None
    d0 = obspy.UTCDateTime(day_start)
    n = SECONDS_PER_DAY * FS
    x = np.zeros(n)
    ok = np.zeros(n, bool)
    for tr in obspy.read(path):
        i0 = int(round((tr.stats.starttime - d0) * FS))
        a, b = max(0, i0), min(n, i0 + tr.stats.npts)
        if b > a:
            x[a:b] = tr.data[a - i0 : b - i0]
            ok[a:b] = True
    first = int(np.argmax(ok))
    if not ok[first]:
        return None, None
    last = n - 1 - int(np.argmax(ok[::-1]))
    gaps = _detrend(x, ok) is not None  # linear detrend over the samples with data
    m = int(taper * FS)
    w = 0.5 * (1 - np.cos(np.pi * np.arange(m) / m))
    x[first : first + m] *= w[: max(0, min(m, n - first))]
    x[max(0, last + 1 - m) : last + 1] *= w[::-1][-min(m, last + 1) :]
    y = bandpass(x, FS, frequency)

    y2 = y.reshape(SECONDS_PER_DAY, FS)
    rms = np.sqrt(np.einsum("ij,ij->i", y2, y2) / FS).astype(np.float32)
    if gaps:
        rms[~ok.reshape(SECONDS_PER_DAY, FS).all(axis=1)] = np.nan
    waves = []
    for s0, length in windows:
        i0, k = int(round(s0 * FS)), int(round(length * FS))
        out = np.full(k, np.nan, np.float32)
        a, b = max(0, i0), min(n, i0 + k)
        if b > a:
            seg = y[a:b].astype(np.float32)
            if gaps:
                seg[~ok[a:b]] = np.nan
            out[a - i0 : b - i0] = seg
        waves.append(out)
    return rms, waves


def process_window(path: str, day_start: str, frequency: tuple[float, float], windows: list[tuple[float, float]], pad: float = 30.0, taper: float = 5.0):
    """
    Like the event part of `process_channel`, but reads only each window ± pad seconds instead of the whole day (used
    when the day's RMS is already cached). The pad keeps the filter's edge effects out of the window. Returns one float32
    array per window (NaN where missing), or None for a missing file.
    """
    if not Path(path).is_file():
        return None
    d0 = obspy.UTCDateTime(day_start)
    out = []
    for s0, length in windows:
        n, k0 = int(round((length + 2 * pad) * FS)), int(round(pad * FS))
        x, ok = np.zeros(n), np.zeros(n, bool)
        a0 = d0 + s0 - pad
        for tr in obspy.read(path, starttime=a0, endtime=a0 + n / FS):
            i0 = int(round((tr.stats.starttime - a0) * FS))
            a, b = max(0, i0), min(n, i0 + tr.stats.npts)
            if b > a:
                x[a:b] = tr.data[a - i0 : b - i0]
                ok[a:b] = True
        w = np.full(int(round(length * FS)), np.nan, np.float32)
        if ok.sum() > 1:
            _detrend(x, ok)
            m = int(taper * FS)
            win = 0.5 * (1 - np.cos(np.pi * np.arange(m) / m))
            x[:m] *= win
            x[-m:] *= win[::-1]
            y = bandpass(x, FS, frequency)[k0 : k0 + len(w)].astype(np.float32)
            y[~ok[k0 : k0 + len(w)]] = np.nan
            w = y
        out.append(w)
    return out


def _day_job(args):
    ch, path, day_start, frequency, windows = args
    return ch, *process_channel(path, day_start, frequency, windows)


def _window_job(args):
    ch, path, day_start, frequency, windows = args
    return ch, None, process_window(path, day_start, frequency, windows)


class _Stations:
    """Channel results → station arrays: RMS = max over the station's channels; waveform = its middle channel with data."""

    def __init__(self, stations: list[dict], n_windows: int, n_samp: int, rms: bool):
        n_st = len(stations)
        self.owner = {}  # channel → [(station index, distance of the channel from the station's middle)]
        for j, s in enumerate(stations):
            mid = (len(s["channels"]) - 1) / 2
            for k, c in enumerate(s["channels"]):
                self.owner.setdefault(c, []).append((j, abs(k - mid)))
        self.rms = np.full((SECONDS_PER_DAY, n_st), np.nan, np.float32) if rms else None
        self.waves = [np.full((n_samp, n_st), np.nan, np.float32) for _ in range(n_windows)]
        self.best = np.full((n_windows, n_st), np.inf)

    def add(self, ch: int, rms, waves) -> None:
        for j, dist in self.owner.get(ch, []):
            if rms is not None and self.rms is not None:
                self.rms[:, j] = np.fmax(self.rms[:, j], rms)
            for e, w in enumerate(waves or []):
                if dist < self.best[e, j] and np.isfinite(w).any():
                    self.best[e, j] = dist
                    self.waves[e][:, j] = w


WORKER_BYTES = 500e6  # one full-day `process_channel` worker: ~390 MB numpy peak (float64 day arrays + filter) + interpreter


def _available_memory() -> float | None:
    """Bytes of physical memory free for new processes, or None if unknown (standard library only, no psutil)."""
    if sys.platform == "win32":
        import ctypes

        class _Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in ("total", "avail", "page_total", "page_avail", "virt_total", "virt_avail", "ext_avail")
            ]

        s = _Status()
        s.length = ctypes.sizeof(_Status)
        return float(s.avail) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else None
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return float(line.split()[1]) * 1024
    except OSError:
        pass
    return None


def auto_workers(n_jobs: int | None = None, per_worker: float = WORKER_BYTES) -> int:
    """Processes for `build_day`: `usable_cpus()` (3/4 of the CPUs, the rest left for others), capped by free memory /
    per_worker and by n_jobs."""
    cpus = usable_cpus()
    mem = _available_memory()
    n = min(cpus, int(mem // per_worker)) if mem else cpus
    if n_jobs is not None:
        n = min(n, n_jobs)
    return max(1, n)


def _run(job, paths: dict[int, str], acc: _Stations, day_start: str, frequency, windows, workers: int, desc: str) -> None:
    jobs = [(c, paths[c], day_start, tuple(frequency), windows) for c in sorted(acc.owner) if c in paths]
    if not workers or workers < 1:  # 0 / None = choose from this computer's CPUs and free memory
        workers = auto_workers(len(jobs))
        logger.info("%s: %d workers (auto)", desc, workers)
    with ProcessPoolExecutor(workers) as pool:
        for ch, rms, waves in tqdm(pool.map(job, jobs, chunksize=4), total=len(jobs), desc=desc):
            acc.add(ch, rms, waves)


def build_day(
    paths: dict[int, str],
    stations: list[dict],
    day_start: str,
    frequency,
    events: list[str],
    half: float,
    event_fs: int = 50,
    workers: int = 0,
    cache: "DayCache | None" = None,
):
    """
    workers: processes reading channel files at once; 0 = automatic (`auto_workers`).
    paths: channel → MiniSEED file. Returns (log_rms (86400, n_st), events for `write_day`, each with the 100 Hz
    trace under "pick" so first-arrival picks run on the original sampling).

    With a `cache` (midas/web/cache.py) only what is missing is computed: no cached RMS → one full-day pass over every
    channel (~5 min for 0708), which also cuts the missing event windows; RMS cached → only the missing event windows
    are read (± 30 s pad); everything cached → no MiniSEED is read at all.
    """
    d0 = np.datetime64(day_start)
    log_rms = cache.load_rms() if cache else None
    have = {t: cache.load_event(t) for t in events} if cache else {}
    need = [t for t in events if have.get(t) is None]
    windows = [(_seconds(t, d0) - half, 2 * half) for t in need]
    n_samp = int(round(2 * half * FS))
    if log_rms is None:
        acc = _Stations(stations, len(need), n_samp, rms=True)
        _run(_day_job, paths, acc, day_start, frequency, windows, workers, "channels (full day)")
        with np.errstate(divide="ignore", invalid="ignore"):
            log_rms = np.log10(acc.rms.astype(np.float64))
        log_rms[~np.isfinite(log_rms)] = np.nan
        if cache:
            cache.save_rms(log_rms)
    elif need:
        acc = _Stations(stations, len(need), n_samp, rms=False)
        _run(_window_job, paths, acc, day_start, frequency, windows, workers, f"channels ({len(need)} event windows)")
    else:
        acc = _Stations(stations, 0, n_samp, rms=False)
    for t, w in zip(need, acc.waves):
        have[t] = w
        if cache:
            cache.save_event(t, w)
    logger.info("RMS: %s; events: %d computed, %d cached", "computed" if acc.rms is not None else "cached", len(need), len(events) - len(need))

    step = FS // event_fs
    out = []
    for t in events:
        w = np.nan_to_num(have[t].astype(np.float64))
        start = str(d0 + np.timedelta64(int(round((_seconds(t, d0) - half) * 1e3)), "ms"))
        out.append(dict(time=t, start=start, fs=event_fs, data=w[::step], pick=dict(fs=FS, data=w)))  # 1–20 Hz band: plain decimation is alias-free
    return log_rms, out
