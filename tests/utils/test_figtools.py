import dascore as dc
import matplotlib.dates as mdates
import numpy as np
import pytest
from obspy import Trace, UTCDateTime

from midas.utils.figtools import patch2figdata, tr2array

T0 = np.datetime64("2026-07-08T15:47:30")


def make_patch(dims=("depth", "time")):
    data = np.arange(12, dtype=float).reshape(3, 4) - 5  # -5 … 6
    coords = {"depth": [10.0, 14.0, 18.0], "time": T0 + np.arange(4) * np.timedelta64(10, "ms")}
    pa = dc.Patch(data=data, coords=coords, dims=("depth", "time"))
    return pa if dims == ("depth", "time") else pa.transpose("time", "depth")


@pytest.mark.parametrize("dims", [("depth", "time"), ("time", "depth")])
def test_patch2figdata_orientation_and_extent(dims):
    data, extent, norm = patch2figdata(make_patch(dims), scale=(3, -2))
    assert data.shape == (3, 4)  # rows = depth, columns = time
    x0 = mdates.date2num(T0.astype("datetime64[ms]").astype("O"))
    assert extent[0] == pytest.approx(x0, abs=1e-9)
    assert (extent[1] - extent[0]) * 86400 == pytest.approx(0.03, abs=1e-5)  # date numbers are days
    assert extent[2:] == [18.0, 10.0]  # bottom edge = deepest
    assert (norm.vmin, norm.vmax, norm.vcenter) == (-2, 3, 0)


def test_patch2figdata_percentile_is_symmetric():
    _, _, n1 = patch2figdata(make_patch(), scale=1.0)
    _, _, n100 = patch2figdata(make_patch(), scale=100)
    assert n1.vmax == n100.vmax == 6.0 and n1.vmin == -6.0


def test_tr2array():
    tr = Trace(data=np.arange(5, dtype=float))
    tr.stats.delta = 0.5
    tr.stats.starttime = UTCDateTime(2026, 7, 8)
    x, y, lim = tr2array(tr, ylim=-3)
    assert lim == (-3, 3)
    assert np.diff(x) * 86400 == pytest.approx([0.5] * 4, abs=1e-5)
    assert tr2array(tr, ylim=(2, -1))[2] == (-1, 2)
    assert tr2array(tr)[2] is None
    np.testing.assert_array_equal(y, tr.data)
