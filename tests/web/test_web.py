import json

import numpy as np
import pytest

from midas.web import build_stations, fiber_lines, load_sections, make_demo, write_day
from midas.web.store import SECONDS_PER_DAY, quantise

GEOMETRY = """# comment lines are skipped
section,leg,stations,approx,channel,lat,lon,depth,label
Surface B (forth),1,1,0,0,24.0000,121.0000,0,a
Surface B (forth),1,1,0,,24.0010,121.0000,0,mid
Surface B (forth),1,1,0,20,24.0020,121.0000,0,b
Hole (down),1,1,0,20,24.0020,121.0000,0,top
Hole (down),1,1,0,30,24.0020,121.0000,40,bottom
Spare,1,0,1,30,24.0020,121.0000,0,x
Spare,1,0,1,32,24.0021,121.0000,0,y
"""


@pytest.fixture
def geometry(tmp_path):
    p = tmp_path / "geometry.csv"
    p.write_text(GEOMETRY, encoding="utf-8")
    return p


def test_sections_interpolate_channels_by_distance(geometry):
    sections, (lat0, lon0) = load_sections(geometry, leg_offset=0)
    surf = sections[0]
    assert surf.channels.tolist() == pytest.approx([0, 10, 20])
    # channel 10 is halfway along the ~221 m route
    assert surf.at(10)[1] - surf.at(0)[1] == pytest.approx(110.574, rel=1e-3)
    hole = sections[1]
    assert hole.at(25)[2] == pytest.approx(20)


def test_leg_offset_moves_hole_east(geometry):
    sections, _ = load_sections(geometry, leg_offset=12)
    hole0 = load_sections(geometry, leg_offset=0)[0][1]
    assert sections[1].xyz[0, 0] - hole0.xyz[0, 0] == pytest.approx(12)


def test_build_stations_groups_channels(geometry):
    sections, _ = load_sections(geometry)
    st = build_stations(sections, every=5, available=set(range(0, 8)))
    surf = [s for s in st if s["section"] == "Surface B (forth)"]
    assert [(s["ch0"], s["ch1"]) for s in surf] == [(0, 4), (5, 9), (10, 14), (15, 19), (20, 20)]
    assert [s["has_data"] for s in surf] == [True, True, False, False, False]
    assert not any(s["section"] == "Spare" for s in st)
    assert [s["id"] for s in st] == list(range(len(st)))
    assert len(fiber_lines(sections)) == 3


def test_stations_carry_surveyed_anchors(geometry):
    sections, _ = load_sections(geometry, leg_offset=12)
    st = build_stations(sections, every=5)
    anchors = {(s["section"], s["ch0"]): s["anchor"] for s in st if "anchor" in s}
    # rows with a channel only: "mid" has none
    assert [a["label"] for a in anchors.values()] == ["a", "b", "top", "bottom"]
    bottom = anchors[("Hole (down)", 30)]
    assert bottom["ch"] == 30 and bottom["depth"] == 40
    top, surf_end = anchors[("Hole (down)", 20)], anchors[("Surface B (forth)", 20)]
    assert (top["x"], top["y"]) == (surf_end["x"], surf_end["y"])  # true position, without the display offset


def test_approx_sections_have_no_anchor(tmp_path):
    p = tmp_path / "geometry.csv"
    p.write_text(GEOMETRY.replace("Spare,1,0,1", "Spare,1,1,1"), encoding="utf-8")
    spare = [s for s in build_stations(load_sections(p)[0], every=5) if s["section"] == "Spare"]
    assert spare and not any("anchor" in s for s in spare)


def test_quantise_keeps_nan_as_zero():
    q = quantise(np.array([np.nan, 0.0, 0.5, 1.0, 2.0]), 0.0, 1.0)
    assert q.tolist() == [0, 1, 128, 255, 255]


def test_write_day_layout(tmp_path, geometry):
    sections, _ = load_sections(geometry)
    stations = build_stations(sections, every=5)
    n = len(stations)
    rng = np.random.default_rng(0)
    log_rms = rng.normal(1, 0.1, (SECONDS_PER_DAY, n))
    log_rms[:, 0] = np.nan
    data = rng.normal(0, 10, (500, n))
    ev = [dict(time="2026-07-08T01:00:05", start="2026-07-08T01:00:00.000", fs=50, data=data)]
    folder = write_day(tmp_path, "d", "2026-07-08T00:00:00", stations, fiber_lines(sections), log_rms, ev, {"units": "counts"})

    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    assert meta["units"] == "counts" and len(meta["stations"]) == n
    assert meta["stations"][0]["median"] is None
    hour = np.fromfile(folder / "rms_00.bin", dtype=np.uint8).reshape(3600, n)
    assert (hour[:, 0] == 0).all() and (hour[:, 1:] > 0).all()
    assert np.fromfile(folder / "overview.bin", dtype=np.uint8).size == 1440 * n
    wav = np.fromfile(folder / "event_0.bin", dtype=np.int16).reshape(500, n)
    scale = np.array(meta["events"][0]["scale"])
    np.testing.assert_allclose(wav * scale / 32767, data, atol=scale.max() / 32767)
    assert json.loads((tmp_path / "index.json").read_text()) == ["d"]


def test_write_day_picks_on_pick_data(tmp_path, geometry):
    sections, _ = load_sections(geometry)
    stations = build_stations(sections, every=5)
    n = len(stations)
    rng = np.random.default_rng(1)
    hi = rng.normal(0, 1, (1000, n))
    ev = [dict(time="2026-07-08T01:00:05", start="2026-07-08T01:00:00.000", fs=50, data=hi[::2], pick=dict(fs=100, data=hi))]
    folder = write_day(tmp_path, "d", "2026-07-08T00:00:00", stations, fiber_lines(sections), np.ones((SECONDS_PER_DAY, n)), ev, {}, arrivals={"half": 0})
    e = json.loads((folder / "meta.json").read_text(encoding="utf-8"))["events"][0]
    assert e["fs"] == 50 and e["n"] == 500 and e["arrivals"]["fs"] == 100


def test_write_day_section_clip_and_label(tmp_path, geometry):
    sections, _ = load_sections(geometry)
    stations = build_stations(sections, every=5)
    n = len(stations)
    data = np.ones((500, n))
    hole = [j for j, s in enumerate(stations) if s["section"] == "Hole (down)"]
    data[:, hole] = 0.1  # a quiet section gets its own, smaller clip
    ev = [dict(time="2026-07-08T01:00:02", start="2026-07-08T01:00:00.000", fs=50, data=data, label="main shock")]
    folder = write_day(tmp_path, "d", "2026-07-08T00:00:00", stations, fiber_lines(sections), np.ones((SECONDS_PER_DAY, n)), ev, {}, clip_window=(0, 5))
    e = json.loads((folder / "meta.json").read_text(encoding="utf-8"))["events"][0]
    assert e["section_clip"] == pytest.approx({"Surface B (forth)": 1.0, "Hole (down)": 0.1})
    assert e["label"] == "main shock"


def test_demo_shapes(geometry):
    sections, _ = load_sections(geometry)
    stations = build_stations(sections, every=5, available=set(range(0, 25)))
    log_rms, events = make_demo(stations, "2026-07-08T00:00:00", [{"time": "2026-07-08T05:00:00", "mag": 2}], fs=50, half=20)
    assert log_rms.shape == (SECONDS_PER_DAY, len(stations))
    no_data = [i for i, s in enumerate(stations) if not s["has_data"]]
    assert np.isnan(log_rms[:, no_data]).all()
    assert events[0]["data"].shape == (2000, len(stations))
    # the event is louder than the noise just before its window
    w = int(5 * 3600)
    assert np.nanmean(log_rms[w : w + 15]) > np.nanmean(log_rms[w - 60 : w - 30])


def test_event_clip_uses_window_after_origin(tmp_path, geometry):
    sections, _ = load_sections(geometry)
    stations = build_stations(sections, every=5)
    n = len(stations)
    log_rms = np.ones((SECONDS_PER_DAY, n))
    data = np.ones((50 * 60, n))  # 60 s at 50 Hz: quiet noise of 1 count ...
    data[50 * 30 : 50 * 35] = 100.0  # ... and a 5 s burst of 100 counts starting at the origin (30 s in)
    ev = [dict(time="2026-07-08T01:00:30", start="2026-07-08T01:00:00.000", fs=50, data=data)]
    folder = write_day(tmp_path, "d", "2026-07-08T00:00:00", stations, fiber_lines(sections), log_rms, ev, {}, clip_window=(0, 5))
    e = json.loads((folder / "meta.json").read_text(encoding="utf-8"))["events"][0]
    assert e["vmax"] == pytest.approx(100) and e["clip_window"] == [0, 5]
    # over the whole window the burst is only 1/12 of the samples, so the 99th percentile would be the burst too;
    # a window before the origin sees only the noise
    folder = write_day(tmp_path, "d2", "2026-07-08T00:00:00", stations, fiber_lines(sections), log_rms, ev, {}, clip_window=(-20, -10))
    assert json.loads((folder / "meta.json").read_text(encoding="utf-8"))["events"][0]["vmax"] == pytest.approx(1)
