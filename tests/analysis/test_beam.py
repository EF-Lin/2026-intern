import numpy as np
import pytest

from midas.analysis import align, depth_delay, semblance

FS = 100.0
Z = np.arange(100) * 4.0  # m
N = 1000


def wave(delay: np.ndarray, t0: float = 5.0) -> np.ndarray:
    """Pulse (about 5 Hz) that reaches channel i at t0 + delay[i]."""
    t = np.arange(N) / FS - t0 - delay[:, None]
    return (1 - 2 * (np.pi * 5 * t) ** 2) * np.exp(-((np.pi * 5 * t) ** 2))


def test_depth_delay_constant_and_profile() -> None:
    np.testing.assert_allclose(depth_delay(Z, 1 / 2000), (Z[-1] - Z) / 2000)
    np.testing.assert_allclose(depth_delay(Z[::-1], 1 / 2000), (Z[-1] - Z[::-1]) / 2000)  # depth decreasing
    slowness = np.where(Z < 200, 1 / 1000, 1 / 2000)
    delay = depth_delay(Z, slowness)
    assert delay[-1] == 0
    np.testing.assert_allclose(delay[0], 196 / 1000 + 4 * 0.75 / 1000 + 196 / 2000)  # 4 m in between: mean slowness


@pytest.mark.parametrize("sign", [1, -1])
def test_right_speed_and_direction_give_the_highest_semblance(sign: int) -> None:
    rng = np.random.default_rng(0)
    data = wave(sign * depth_delay(Z, 1 / 2000)) + rng.normal(0, 0.3, (len(Z), N))
    speeds = [1000, 1500, 2000, 2500, 4000]
    peak = {(s, v): semblance(align(data, s * depth_delay(Z, 1 / v), FS), 20).max() for s in (1, -1) for v in speeds}
    assert max(peak, key=peak.get) == (sign, 2000)
    beam = align(data, sign * depth_delay(Z, 1 / 2000), FS).mean(0)
    assert abs(np.argmax(beam) - 500) <= 1  # the time at the deepest channel


def test_align_fraction_of_a_sample() -> None:
    delay = np.linspace(-0.05, 0.05, len(Z)) + 0.0037
    np.testing.assert_allclose(align(wave(delay), delay, FS), wave(np.zeros(len(Z))), atol=1e-6)


def test_align_ends() -> None:
    x = np.zeros((2, 50))
    x[0, 2], x[1, 47] = 1, 1
    delay = np.array([0.05, -0.05])  # both pulses leave the window
    np.testing.assert_allclose(align(x, delay, FS), 0, atol=1e-12)
    back = align(x, delay, FS, wrap=True)
    assert [int(np.argmax(r)) for r in back] == [47, 2]
    np.testing.assert_allclose(back.max(1), 1)


def test_semblance_values_and_window() -> None:
    same = np.tile(np.sin(np.arange(200) / 5), (8, 1))
    np.testing.assert_allclose(semblance(same, 20), 1)
    noise = np.random.default_rng(1).normal(size=(50, 20000))
    assert semblance(noise, 100).mean() == pytest.approx(1 / 50, rel=0.05)
    np.testing.assert_array_equal(semblance(np.zeros((3, 50)), 10), 0)
    x = np.random.default_rng(2).normal(size=(5, 100))
    w = x[:, 50 - 12:50 + 12]
    assert semblance(x, 24)[50] == pytest.approx((w.sum(0) ** 2).sum() / (5 * (w**2).sum()))


def test_errors() -> None:
    with pytest.raises(ValueError, match="one delay per channel"):
        align(np.zeros((3, 10)), np.zeros(4), FS)
    with pytest.raises(ValueError, match="window"):
        semblance(np.zeros((3, 10)), 11)
