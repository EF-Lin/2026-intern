import sys
import types

import dascore as dc
import numpy as np
import pandas as pd

from midas.analysis import Phase


def fake_das_ml(monkeypatch, calls):
    mod = types.ModuleType("DAS_ML")
    mod.preload_model = lambda device: calls.append(("preload", device))

    def phasenet_das(data, timestamp, ev_id, dt):
        calls.append(("run", data.dtype, timestamp, ev_id, dt))
        return pd.DataFrame({"channel_index": [0, 1], "phase_type": ["P", "S"]})

    mod.phasenet_das = phasenet_das
    monkeypatch.setitem(sys.modules, "DAS_ML", mod)


def make_patch():
    time = np.datetime64("2026-07-08T15:47:30") + np.arange(50) * np.timedelta64(10, "ms")
    return dc.Patch(data=np.zeros((3, 50)), coords={"depth": [0.0, 4.0, 8.0], "time": time}, dims=("depth", "time"))


def test_save_returns_path_and_never_overwrites(monkeypatch, tmp_path):
    calls = []
    fake_das_ml(monkeypatch, calls)
    runner = Phase().run_patch(make_patch(), ev_id="e1")
    assert calls[0] == ("preload", "cpu")
    assert calls[1][1] == np.float32 and calls[1][3] == "e1" and abs(calls[1][4] - 0.01) < 1e-12
    assert calls[1][2].startswith("2026-07-08T15:47:30.000000")

    first = runner.save("p.csv", folder=str(tmp_path))
    second = runner.save("p.csv", folder=str(tmp_path))
    assert first.endswith("p.csv") and second.endswith("p (1).csv")
    assert pd.read_csv(first)["phase_type"].tolist() == ["P", "S"]
