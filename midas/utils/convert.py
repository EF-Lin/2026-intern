import re
from typing import Any

import numpy as np
from obspy import UTCDateTime

# accepted time strings: 2026-08-09T12:00:00 | 2026/08/09 12:00:00 | 20260809 12:00:00 (+ optional fraction / Z)
_TIME = re.compile(r"(\d{4})[-/]?(\d{2})[-/]?(\d{2})[T\s](\d{2}):(\d{2}):(\d{2})")


def to_datetime64(t: Any) -> np.datetime64:
    """One time (string in the formats above, np.datetime64 or UTCDateTime) → datetime64[ns]."""
    if isinstance(t, np.datetime64):
        return t.astype("datetime64[ns]")
    if isinstance(t, UTCDateTime):
        return np.datetime64(t.ns, "ns")
    return np.datetime64(_TIME.sub(r"\1-\2-\3T\4:\5:\6", str(t).strip()).rstrip("Z"), "ns")


def to_utc(t: Any) -> UTCDateTime:
    """One time (same inputs as `to_datetime64`) → obspy UTCDateTime."""
    return UTCDateTime(ns=int(to_datetime64(t).astype(np.int64)))


def time_range(r: tuple[Any, Any]) -> tuple[np.datetime64, np.datetime64]:
    """
    (time, seconds) → (time - seconds, time + seconds); (time, time) → both converted. Seconds may be fractional.
    Returns datetime64[ns]; use `to_utc` on each end where obspy needs UTCDateTime.
    """
    t0 = to_datetime64(r[0])
    if isinstance(r[1], (int, float, np.integer, np.floating)) and not isinstance(r[1], bool):
        half = np.timedelta64(int(round(float(r[1]) * 1e9)), "ns")
        return t0 - half, t0 + half
    return t0, to_datetime64(r[1])


MAIN_TOL = 5.0  # seconds: the same quake is listed a few seconds apart in different tables (e.g. 15:47:28 vs 15:47:32)


def near_time(times, t: Any, tol: float = MAIN_TOL) -> np.ndarray:
    """Boolean mask of `times` (anything `to_datetime64` reads) within ±tol seconds of `t`."""
    t0 = to_datetime64(t)
    diff = np.array([abs(int((to_datetime64(x) - t0) / np.timedelta64(1, "ms"))) for x in times], dtype=np.int64)
    return diff <= tol * 1e3
