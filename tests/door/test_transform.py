import numpy as np
import pytest
from obspy import Stream, Trace, UTCDateTime

from midas.door.transform import to_array, transfer

T0 = UTCDateTime(2026, 7, 8, 0, 0, 0)


def make_stream(delta: float = 0.01, stations=("00010", "00011", "00013"), lengths=(100, 105, 110)) -> Stream:
    traces = []
    for sta, n in zip(stations, lengths):
        tr = Trace(data=np.arange(n, dtype=np.float64))
        tr.stats.station = sta
        tr.stats.delta = delta
        tr.stats.starttime = T0
        traces.append(tr)
    return Stream(traces)


def test_transfer_start() -> None:
    pa, stations = transfer(make_stream(), start=20)
    assert pa.dims == ("depth", "time")
    assert pa.data.shape == (3, 100)
    np.testing.assert_allclose(pa.get_array("depth"), [20, 24, 32])
    assert stations == ("00010", "00013")


def test_transfer_spacing_positional_and_keyword() -> None:
    pa1, _ = transfer(make_stream(), 2)
    pa2, _ = transfer(make_stream(), spacing=2, start=1.5)
    np.testing.assert_allclose(pa1.get_array("depth"), [0, 2, 6])
    np.testing.assert_allclose(pa2.get_array("depth"), [1.5, 3.5, 7.5])


def test_transfer_r_alias_deprecated() -> None:
    with pytest.warns(DeprecationWarning):
        pa, _ = transfer(make_stream(), r=2, start=10)
    np.testing.assert_allclose(pa.get_array("depth"), [10, 12, 16])


@pytest.mark.parametrize("delta", [0.01, 0.001, 1 / 3000])
def test_transfer_time_axis(delta: float) -> None:
    n = 5000
    pa, _ = transfer(make_stream(delta=delta, lengths=(n, n, n)))
    time = pa.get_array("time")
    assert time[0] == np.datetime64("2026-07-08T00:00:00", "ns")
    expected_step = np.timedelta64(int(round(delta * 1e9)), "ns")
    assert np.all(np.diff(time) == expected_step)
    # step is rounded to whole ns (keeps the axis evenly sampled), so drift is <= 0.5 ns per sample;
    # rates with an integer-ns period (100 Hz, 1000 Hz) are exact
    true_last_ns = (n - 1) * delta * 1e9
    got_last_ns = (time[-1] - time[0]).astype("timedelta64[ns]").astype(np.int64)
    assert abs(got_last_ns - true_last_ns) <= 0.5 * (n - 1) + 1e-6
    if delta in (0.01, 0.001):
        assert got_last_ns == round(true_last_ns)


def piece(sta: str, first: int, values) -> Trace:
    """Trace of channel `sta` whose first sample is `first` samples after T0."""
    tr = Trace(data=np.asarray(values, dtype=np.int32))
    tr.stats.station = sta
    tr.stats.delta = 0.01
    tr.stats.starttime = T0 + first * 0.01
    return tr


def test_to_array_gap_late_start_early_end() -> None:
    st = Stream([
        piece("00011", 0, [1, 2, 3]), piece("00011", 5, [6, 7, 8]),  # gap in the middle
        piece("00010", 2, [3, 4, 5, 6, 7, 8]),  # starts late, and is listed second
        piece("00013", 0, [1, 2, 3, 4]),  # stops early
    ])
    data, gap = to_array(st)
    np.testing.assert_array_equal(data, [[1, 2, 3, 0, 0, 6, 7, 8], [0, 0, 3, 4, 5, 6, 7, 8], [1, 2, 3, 4, 0, 0, 0, 0]])
    np.testing.assert_array_equal(gap, data == 0)
    assert data.dtype == np.int32
    assert [len(tr.data) for tr in st] == [3, 3, 6, 4]  # the Stream is not changed


def test_to_array_window() -> None:
    st = Stream([piece("00010", 0, np.arange(1, 101)), piece("00011", 200, [9])])
    data, gap = to_array(st, (T0 + 0.5, 0.02))
    np.testing.assert_array_equal(data, [[49, 50, 51, 52, 53], [0] * 5])
    np.testing.assert_array_equal(gap.all(axis=1), [False, True])  # a channel without data in the window keeps its row
    data, gap = to_array(st, (T0 - 0.02, T0 + 0.02))  # window starts before the data
    np.testing.assert_array_equal(data[0], [0, 0, 1, 2, 3])
    np.testing.assert_array_equal(gap[0], [True, True, False, False, False])


def test_to_array_merged_stream_and_real_zero() -> None:
    st = Stream([piece("00010", 0, [0, 5]), piece("00010", 3, [7])]).merge()
    data, gap = to_array(st)
    np.testing.assert_array_equal(data, [[0, 5, 0, 7]])
    np.testing.assert_array_equal(gap, [[False, False, True, False]])  # a recorded 0 is not a gap


def test_to_array_same_as_transfer_without_gaps() -> None:
    st = make_stream(lengths=(100, 100, 100))
    data, gap = to_array(st)
    np.testing.assert_array_equal(data, transfer(st)[0].data)
    assert not gap.any()


def test_to_array_errors() -> None:
    with pytest.raises(ValueError, match="empty"):
        to_array(Stream())
    with pytest.raises(ValueError, match="sampling"):
        to_array(Stream([*make_stream(), *make_stream(delta=0.02)]))
    with pytest.raises(ValueError, match="window"):
        to_array(make_stream(), (T0 + 1, T0))
