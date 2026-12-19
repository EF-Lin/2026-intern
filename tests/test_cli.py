import pytest

from midas import __main__ as cli
from midas import tasks

CONFIG = """
[search]
folder = "data/20260708"
date = 2026-07-08

[processing]
frequency = [1, 20]
"""


@pytest.fixture
def config(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(CONFIG, encoding="utf-8")
    return p


@pytest.fixture
def ran(monkeypatch):
    """Replace every task by a recorder: list of (task name, config dict)."""
    calls = []
    fake = {name: (lambda cfg, name=name: calls.append((name, cfg))) for name in tasks.TASKS}
    monkeypatch.setattr(cli, "TASKS", fake)
    return calls


def test_help_lists_every_task(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    for name in ("draw", "mini_2_h5", "pn", "fk", "compareAB", "updown", "hist_lags", "hist_vap", "web_demo", "web_day"):
        assert name in out


def test_unknown_task_is_rejected(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["nope"])
    assert e.value.code == 2


def test_tasks_run_in_order_with_the_config(config, ran):
    assert cli.main(["fk", "updown", "--config", str(config)]) == 0
    assert [name for name, _ in ran] == ["fk", "updown"]
    assert ran[0][1]["processing"]["frequency"] == [1, 20]


def test_folder_override_drops_config_date(config, ran, tmp_path):
    day = tmp_path / "20260728"
    day.mkdir()
    cli.main(["draw", "--config", str(config), "--folder", str(day)])
    cfg = ran[0][1]
    assert cfg["search"]["folder"] == str(day) and "date" not in cfg["search"]
    assert tasks.search(cfg).julday == 209  # the folder name's day, not the config's 2026-07-08


def test_date_override(config, ran, tmp_path):
    cli.main(["draw", "--config", str(config), "--folder", str(tmp_path), "--date", "2026-11-01"])
    assert tasks.search(ran[0][1]).julday == 305


def test_every_task_takes_the_config_dict():
    import inspect

    for name, func in tasks.TASKS.items():
        assert list(inspect.signature(func).parameters) == ["cfg"], name


def test_label_main_shock_picks_the_nearest_event_within_tolerance():
    events = [{"time": "2026-07-08T15:47:20"}, {"time": "2026-07-08T15:47:28"}, {"time": "2026-07-08T16:00:00"}]
    tasks.label_main_shock(events, "2026-07-08T15:47:32")
    assert [ev.get("label") for ev in events] == [None, "main shock", None]
    far = [{"time": "2026-07-08T15:40:00"}]
    tasks.label_main_shock(far, "2026-07-08T15:47:32")
    assert "label" not in far[0]
    tasks.label_main_shock([], "2026-07-08T15:47:32")


def test_hist_highlights_the_main_shock_row_a_few_seconds_off(tmp_path, monkeypatch):
    import pandas as pd

    from midas.plot import hist

    df = pd.DataFrame({"Time": ["2026-07-08T15:40:00", "2026-07-08T15:47:28", "2026-07-08T16:00:00"], "lags_AB": [1.0, 7.0, 3.0]})
    seen = []
    orig = hist.plt.Axes.axvline

    def spy(self, x=0, *a, **k):
        seen.append(x)
        return orig(self, x, *a, **k)

    monkeypatch.setattr(hist.plt.Axes, "axvline", spy)
    hist.plot_hist(df, "lags_AB", binwidth=1, xlabel="x", title="t", output=str(tmp_path / "h.png"), highlight_time="2026-07-08T15:47:32")
    assert seen == [7.0]
