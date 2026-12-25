import matplotlib.pyplot as plt
import numpy as np
import pytest

from midas.plot import section

T = np.arange(-2, 3, 0.5)  # 10 samples, seconds after an event
Z = np.arange(5) * 100.0


@pytest.fixture
def ax():
    fig, ax = plt.subplots(figsize=(5, 5), dpi=100)
    yield ax
    plt.close(fig)


def colour(ax, t: float, z: float) -> np.ndarray:
    """RGB of the drawn figure at time t and depth z."""
    fig = ax.get_figure()
    fig.canvas.draw()
    x, y = ax.transData.transform((t, z))
    img = np.asarray(fig.canvas.buffer_rgba())
    return img[img.shape[0] - 1 - int(y), int(x), :3].astype(int)


@pytest.mark.parametrize("flip", [False, True])
def test_section_time_depth_and_sign(ax, flip: bool) -> None:
    data = np.zeros((5, 10))
    data[4, 0] = 1  # deepest channel, first sample
    data[0, 9] = -1  # shallowest channel, last sample
    section(ax, data[::-1] if flip else data, T, Z[::-1] if flip else Z, limit=1)
    assert ax.get_ylim() == (400, 0)  # deepest at the bottom, also when the array runs upwards
    assert ax.get_xlim() == (T[0], T[-1])
    r, g, b = colour(ax, -1.9, 380)
    assert r > 100 and g < 50 and b < 50  # positive = red
    r, g, b = colour(ax, 2.4, 20)
    assert b > 60 and r < 50 and g < 50  # negative = blue
    np.testing.assert_allclose(colour(ax, 0.2, 200), 255, atol=3)  # zero = white


def test_section_draws_only_the_image(ax) -> None:
    im = section(ax, np.zeros((5, 10)), T, Z, limit=5, cmap="magma")
    assert im.get_clim() == (-5, 5) and im.get_cmap().name == "magma"
    assert len(ax.get_figure().axes) == 1 and ax.get_title() == "" and ax.get_xlabel() == ""


def test_section_errors(ax) -> None:
    with pytest.raises(ValueError, match="depth, time"):
        section(ax, np.zeros((10, 5)), T, Z, limit=1)
    with pytest.raises(ValueError, match="depth must be evenly"):
        section(ax, np.zeros((5, 10)), T, [0, 100, 200, 300, 900], limit=1)
