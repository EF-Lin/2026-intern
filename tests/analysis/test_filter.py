import numpy as np
import obspy
import pytest
from dascore import Patch

from midas.analysis import Water, bandpass, bridge
from midas.plot import Finger

FS = 100
N = 6000  # 60 s
SPIKE = 3000  # impulse at 30 s


def _impulse() -> np.ndarray:
    x = np.zeros(N)
    x[SPIKE] = 1.0
    return x


def test_bandpass_zero_phase_keeps_arrival_time():
    y = bandpass(_impulse(), FS, (1, 20))
    assert int(np.argmax(np.abs(y))) == SPIKE
    assert np.allclose(y[SPIKE - 50 : SPIKE], y[SPIKE + 50 : SPIKE : -1])  # symmetric around the spike


def test_bandpass_keeps_float32():
    assert bandpass(_impulse().astype(np.float32), FS, (1, 20)).dtype == np.float32


def test_finger_process_is_zero_phase():
    tr = obspy.Trace(_impulse())
    tr.stats.sampling_rate = FS
    fi = Finger(obspy.Stream([tr])).process()
    assert int(np.argmax(np.abs(fi.st[0].data))) == SPIKE


def test_water_process_matches_bandpass():
    data = np.vstack([_impulse(), np.roll(_impulse(), 100)])
    time = np.datetime64("2026-07-08T00:00:00") + np.arange(N) * np.timedelta64(10, "ms")
    pa = Patch(data=data, coords={"depth": [0.0, 4.0], "time": time}, dims=("depth", "time"))
    out = Water(pa).process(taper=0.01).pa.data
    assert [int(np.argmax(np.abs(r))) for r in out] == [SPIKE, SPIKE + 100]


def test_water_process_without_filter():
    time = np.datetime64("2026-07-08T00:00:00") + np.arange(N) * np.timedelta64(10, "ms")
    pa = Patch(data=np.vstack([_impulse(), _impulse()]), coords={"depth": [0.0, 4.0], "time": time}, dims=("depth", "time"))
    out = Water(pa).process(frequency=None).pa.data
    assert out[0, SPIKE] == pytest.approx(1 - 1 / N, rel=1e-3)  # only demean / detrend / taper


@pytest.mark.parametrize("before, after", [(2, 2), (1, 1), (1, 3), (2, 3), (0, 0)])
def test_bridge_replaces_only_the_given_samples(before: int, after: int) -> None:
    raw = np.random.default_rng(0).integers(-500, 500, (3, 50))
    keep = raw.copy()
    out = bridge(raw, 20, before=before, after=after)
    k = np.arange(20 - before, 21 + after)
    lo, hi = k[0] - 1, k[-1] + 1
    np.testing.assert_allclose(out[:, k], [np.interp(k, [lo, hi], [x[lo], x[hi]]) for x in raw])
    np.testing.assert_array_equal(np.delete(out, k, axis=1), np.delete(raw, k, axis=1))
    np.testing.assert_array_equal(raw, keep)  # the input is not changed


def test_bridge_removes_pulse_on_a_line() -> None:
    line = np.arange(30, dtype=np.float32) * 2
    x = line.copy()
    x[10] += 1000
    out = bridge(x, 10)
    assert out.dtype == np.float32
    np.testing.assert_allclose(out, line, rtol=1e-6)


def test_bridge_axis() -> None:
    x = np.random.default_rng(1).normal(size=(4, 40))
    np.testing.assert_array_equal(bridge(x.T, 15, axis=0), bridge(x, 15).T)


def test_bridge_edges() -> None:
    x = np.arange(10.0)
    np.testing.assert_allclose(bridge(x, 3), x)  # first sample that still has a neighbour before it
    np.testing.assert_allclose(bridge(x, 6), x)
    for sample in (-1, 2, 7, 10):
        with pytest.raises(ValueError, match="both sides"):
            bridge(x, sample)
    with pytest.raises(ValueError, match="0 or more"):
        bridge(x, 5, before=-1)
