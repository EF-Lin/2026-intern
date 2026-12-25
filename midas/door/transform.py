import warnings
from typing import Any, Optional

import numpy as np
from dascore import Patch, write
from obspy import Stream

from midas.utils import check_file, time_range, to_utc


def transfer(
    st: Stream,
    spacing: float = 4.0,
    start: float = 0.0,
    *,
    r: Optional[float] = None,
) -> tuple[Patch, tuple[str, str]]:
    """
    Convert an obspy Stream (one trace per DAS channel) into a dascore Patch with dims (depth, time).

    Parameters
    ----------
    st : Stream
        Traces whose ``stats.station`` is the channel number. NOTE: ``st`` is trimmed in place
        to the common time window of all traces.
    spacing : float
        Channel spacing in metres (default 4.0).
    start : float
        Depth in metres assigned to the first trace ``st[0]``.
    r : float, optional
        Deprecated alias of ``spacing``.

    Depth of each trace = ``start + (station - station_of_st[0]) * spacing`` (metres).

    Returns
    -------
    (Patch, (first_station, last_station))
    """
    if r is not None:
        warnings.warn("transfer(r=...) is deprecated; use spacing=...", DeprecationWarning, stacklevel=2)
        spacing = r

    st.trim(starttime=max([tr.stats.starttime for tr in st]), endtime=min([tr.stats.endtime for tr in st]))
    n = min([len(tr.data) for tr in st])
    data = np.vstack([tr.data[:n] for tr in st])

    # nanosecond resolution with rounding, so e.g. 1000 Hz (delta=0.001) is not truncated to 999 us
    step = np.timedelta64(int(round(st[0].stats.delta * 1e9)), "ns")
    time = np.datetime64(int(st[0].stats.starttime.ns), "ns") + np.arange(data.shape[1]) * step

    stations = np.array([int(tr.stats.station) for tr in st])
    depth = start + (stations - stations[0]) * spacing

    patch = Patch(
        data=data,
        coords={
            "time": time,
            "depth": depth,
        },
        dims=("depth", "time"),
    )

    return patch, (st[0].stats.station, st[-1].stats.station)


def to_array(st: Stream, time: Optional[tuple[Any, Any]] = None) -> tuple[np.ndarray, np.ndarray]:
    """
    Put an obspy Stream on one time grid, also when channels have gaps, start late or stop early.

    Unlike ``transfer``, a channel may consist of several traces and nothing is trimmed to the common window.

    Parameters
    ----------
    st : Stream
        Traces whose ``stats.station`` is the channel number, all with the same sampling rate. Not changed.
    time : (time, range(s)) | (time, time), optional
        Window of the result, both ends included (same format as ``load_mini``). ``None`` = first to last sample in ``st``.

    Returns
    -------
    (data, gap)
        Both (channel, sample); one row per channel, in the order the channels first appear in ``st``.
        ``data`` keeps the type of the traces and is 0 where there is no data; ``gap`` is True there.
        Column ``i`` is ``i * delta`` seconds after the start of the window (to the nearest sample).
        Where traces of one channel overlap, the later one in ``st`` is used.
    """
    if not len(st):
        raise ValueError("empty Stream")
    delta = st[0].stats.delta
    if any(not np.isclose(tr.stats.delta, delta, rtol=1e-6) for tr in st):
        raise ValueError("traces have different sampling rates")
    if time is None:
        t0, t1 = min(tr.stats.starttime for tr in st), max(tr.stats.endtime for tr in st)
    else:
        t0, t1 = (to_utc(t) for t in time_range(time))

    def index(t):
        return int(round((t.ns - t0.ns) / 1e9 / delta))

    n = index(t1) + 1
    if n < 1:
        raise ValueError(f"window ends before it starts: {t0} - {t1}")
    rows = {sta: i for i, sta in enumerate(dict.fromkeys(tr.stats.station for tr in st))}
    data = np.zeros((len(rows), n), np.result_type(*(tr.data for tr in st)))
    gap = np.ones(data.shape, bool)
    for tr in st:
        first = index(tr.stats.starttime)
        a, b = max(first, 0), min(first + len(tr.data), n)
        if a >= b:
            continue
        part = tr.data[a - first:b - first]
        ok = ~np.ma.getmaskarray(part)  # Stream.merge() marks gaps with a masked array
        i = rows[tr.stats.station]
        data[i, a:b][ok] = np.ma.getdata(part)[ok]
        gap[i, a:b][ok] = False
    return data, gap


def save(pa: Patch, name: str = "untitled") -> Patch:
    write(pa, path=check_file(f"{name}.h5"), file_format="dasdae")
    return pa
