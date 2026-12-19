import csv
import gc
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional

import dascore as dc
import obspy as op
from tqdm import tqdm

from midas.utils import time_range, to_utc, usable_cpus


def load_mini(files: list | str, time: Optional[tuple[Any, Any]] = None, *, pad: float = 0.0) -> op.Stream:
    """
    Read MiniSEED file(s) into one obspy Stream.

    Parameters
    ----------
    files : list | str
        One path or a list of paths.
    time : (time, range(s)) | (time, time), optional
        Only read this time window (same format as ``Water.cut``). MiniSEED records outside the
        window are skipped instead of decoded, which is much faster and uses far less memory than
        reading the whole day and cutting afterwards. ``None`` reads the whole file.
    pad : float
        Extra seconds read on both sides of ``time``. Filtering / tapering a short window distorts
        its edges, so read with padding, ``Water(...).process()``, then ``.cut()`` back to the window.

    When the same stations are cut at many different times (e.g. ``compareAB``), reading the whole
    file once and cutting in memory is faster than re-reading each window.
    """
    if time is None:
        starttime = endtime = None
    else:
        t0, t1 = time_range(time)
        starttime = to_utc(t0) - pad
        endtime = to_utc(t1) + pad

    if isinstance(files, str):
        files = [files]

    # format="MSEED" skips obspy's per-file format / tar / gzip probing; libmseed releases the GIL while decoding, so
    # threads read several files at once (~3-4x faster for a segment). ex.map keeps the order of `files`.
    def read(f):
        return op.read(f, format="MSEED", starttime=starttime, endtime=endtime)

    data = op.Stream()
    empty = []
    # Garbage collection must not run inside a reader thread: a closed matplotlib figure (TkAgg) leaves Tk objects
    # whose __del__ only works on the main thread ("Tcl_AsyncDelete: async handler deleted by the wrong thread" kills
    # the process). So collect here on the main thread and pause automatic collection while the threads read.
    gc.collect()
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        with ThreadPoolExecutor(max(1, min(usable_cpus(), len(files)))) as ex:
            for f, st in tqdm(zip(files, ex.map(read, files)), total=len(files), desc="Reading Data", disable=len(files) == 1):
                if time is not None and not any(tr.stats.npts for tr in st):
                    empty.append(f)
                data += st
    finally:
        if was_enabled:
            gc.enable()

    if empty:
        raise ValueError(f"{len(empty)} file(s) have no data in {starttime} - {endtime}: {empty}")
    return data


def load_csv(path: str) -> list[dict]:
    path = os.path.normpath(path)
    with open(path, 'r', encoding="utf-8-sig") as f:
        file = list(csv.DictReader(f))
    return file


def load_h5(path: str) -> dc.Patch:
    path = os.path.normpath(path)
    res = dc.read(path, "dasdae")
    return res[0] if hasattr(res, "__getitem__") and not isinstance(res, dc.Patch) else res
