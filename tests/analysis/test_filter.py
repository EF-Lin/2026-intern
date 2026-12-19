import numpy as np
import obspy
import pytest
from dascore import Patch

from midas.analysis import Water, bandpass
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
