import dascore as dc
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from obspy import Stream, Trace, UTCDateTime

from midas.plot import Fall, Finger, Folk, Wiggle, plot_hist
from midas.plot.common import grid, save_figure, titles

T0 = np.datetime64("2026-07-08T15:47:30")
DT = 0.01
SPACING = 4.0


def plane_wave(f=10.0, v=2000.0, n_ch=100, n_t=200) -> dc.Patch:
    """cos(2π f (t - x / v)) on n_ch channels SPACING m apart, 100 Hz."""
    x = np.arange(n_ch) * SPACING
    t = np.arange(n_t) * DT
    data = np.cos(2 * np.pi * f * (t[None, :] - x[:, None] / v))
    time = T0 + (t * 1e9).astype("timedelta64[ns]")
    return dc.Patch(data=data, coords={"depth": x, "time": time}, dims=("depth", "time"))


def test_titles():
    assert titles(None, 2, "d") == ["d", "d"]
    assert titles("a", 3, "d") == ["a", "a", "a"]
    assert titles(["a", "b"], 2, "d") == ["a", "b"]


@pytest.mark.parametrize("n, rows_cols", [(1, (1, 1)), (2, (2, 1)), (3, (3, 1)), (4, (2, 2)), (5, (3, 2))])
def test_grid(n, rows_cols):
    assert grid(n) == rows_cols
    assert grid(n, vertical=False) == rows_cols[::-1]
    assert rows_cols[0] * rows_cols[1] >= n


def test_save_figure_never_overwrites_and_closes(tmp_path):
    paths = []
    for _ in range(2):
        fig = plt.figure()
        paths.append(save_figure(fig, str(tmp_path), "x", dpi=50))
        assert not plt.fignum_exists(fig.number)
    assert paths[0].endswith("x.png") and paths[1].endswith("x (1).png")


def test_fall_panels_and_save(tmp_path):
    pa = plane_wave()
    fall = Fall([pa, pa, pa]).set_plot(figsize=(4, 2), title=["a", "b", "c"], scale=(-1, 1))
    axes = [ax for ax in fall.fig.axes if ax.get_title()]
    assert [ax.get_title() for ax in axes] == ["a", "b", "c"]
    image = axes[0].images[0]
    assert image.norm.vmin == -1 and image.norm.vmax == 1
    fall.waterfall_save(folder=str(tmp_path), dpi=50, filename="w")
    assert (tmp_path / "w.png").exists()


def test_folk_finds_the_plane_wave(tmp_path):
    folk = Folk(plane_wave(f=10.0, v=2000.0)).set_plot(figsize=(4, 3), v_lines={"2 km/s": 2000.0})
    (info,) = folk.info
    assert abs(info["peak_f"]) == pytest.approx(10.0, abs=0.5)
    assert abs(info["peak_k"]) == pytest.approx(10.0 / 2000.0, abs=1 / (100 * SPACING))
    assert abs(info["v_ap"]) == pytest.approx(2000.0, rel=0.2)
    folk.fk_save(folder=str(tmp_path), dpi=50, filename="fk")
    assert (tmp_path / "fk.png").exists()


def test_wiggle_traces_and_save(tmp_path):
    pa = plane_wave(n_ch=20)
    wig = Wiggle([pa, pa]).set_plot(figsize=(3, 4), every=4, color=["k", "r"])
    left, right = [ax for ax in wig.fig.axes]
    assert len(left.lines) == 5 and len(right.lines) == 5  # channels 0, 4, 8, 12, 16
    assert right.lines[0].get_color() == "r"
    wig.wiggle_save(folder=str(tmp_path), dpi=50, filename="wig")
    assert (tmp_path / "wig.png").exists()


def make_stream(n=3, seconds=60):
    traces = []
    for i in range(n):
        tr = Trace(data=np.sin(np.arange(int(seconds / DT)) * 2 * np.pi * 5 * DT) + i)
        tr.stats.station = f"{1000 + i:05d}"
        tr.stats.delta = DT
        tr.stats.starttime = UTCDateTime(2026, 7, 8, 15, 47, 0)
        traces.append(tr)
    return Stream(traces)


def test_finger_time_range_process_and_save(tmp_path):
    fi = Finger(make_stream()).process()
    for tr in fi.st:  # demean + zero-phase bandpass: the offsets i are gone
        assert abs(tr.data[1000:-1000].mean()) < 0.05
    fi.set_time_range("2026-07-08T15:47:30", d=5)
    assert fi.time_range == ("2026-07-08T15:47:25", "2026-07-08T15:47:35")
    fi.focus_save(folder=str(tmp_path), dpi=50, figsize=(4, 3))
    assert (tmp_path / "2026-07-08T154725_wave_plot.png").exists()
    assert len(fi.select()[0]) == 1001


def test_plot_hist_writes_and_leaves_style_alone(tmp_path):
    before = dict(plt.rcParams)
    df = pd.DataFrame({"Time": ["2026-07-08T15:47:28", "2026-07-08T16:00:00", "2026-07-08T17:00:00"], "v": [1.0, 2.0, np.inf]})
    out = plot_hist(df, "v", binwidth=0.5, xlabel="v", title="t", output=str(tmp_path / "h.png"), dpi=50, highlight_time="2026-07-08T15:47:32")
    assert out.endswith("h.png") and (tmp_path / "h.png").exists()
    assert dict(plt.rcParams) == before
