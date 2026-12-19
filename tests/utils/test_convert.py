import numpy as np
import pytest
from obspy import UTCDateTime

from midas.utils import time_range, to_datetime64, to_utc


@pytest.mark.parametrize(
    "date, expected",
    [
        (("2026-08-09T12:00:00", "2026/08/09 12:10:00"), ("2026-08-09T12:00:00", "2026-08-09T12:10:00")),
        (("2026/08/09 12:00:00", 10), ("2026-08-09T11:59:50", "2026-08-09T12:00:10")),
        (("2026/08/09T12:00:00", "20260809 14:00:00"), ("2026-08-09T12:00:00", "2026-08-09T14:00:00")),
        (("2026-08-09T12:00:00", 0.25), ("2026-08-09T11:59:59.75", "2026-08-09T12:00:00.25")),  # fractional seconds
        ((np.datetime64("2026-08-09T12:00:00"), np.int64(2)), ("2026-08-09T11:59:58", "2026-08-09T12:00:02")),
        ((UTCDateTime("2026-08-09T12:00:00"), "2026-08-09T12:00:01.5Z"), ("2026-08-09T12:00:00", "2026-08-09T12:00:01.5")),
    ],
)
def test_time_range(date, expected) -> None:
    got = time_range(date)
    assert got == tuple(np.datetime64(e, "ns") for e in expected)
    assert all(g.dtype == np.dtype("datetime64[ns]") for g in got)


def test_to_utc_round_trip() -> None:
    t = "2026-07-08T15:47:32.123456789"
    assert to_utc(t) == UTCDateTime(t)
    assert to_datetime64(to_utc("2026/07/08 15:47:32")) == np.datetime64("2026-07-08T15:47:32")


def test_near_time() -> None:
    from midas.utils import near_time

    times = ["2026-07-08T15:47:28", "2026-07-08T15:47:32", "2026-07-08T15:50:00", np.datetime64("2026-07-08T15:47:37.5")]  # 4 s, 0 s, far, 5.5 s
    assert near_time(times, "2026-07-08T15:47:32").tolist() == [True, True, False, False]
    assert near_time(times, "2026-07-08T15:47:32", tol=10).tolist() == [True, True, False, True]
