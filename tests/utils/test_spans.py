import numpy as np
import pytest

from midas.utils import blank, clear

SPANS = [(10.0, 20.0), (50.0, 51.0)]


def test_clear_window_must_not_touch_a_span() -> None:
    t = np.array([5.0, 7.0, 8.0, 15.0, 21.0, 22.0, 49.0, 60.0])
    np.testing.assert_array_equal(clear(t, SPANS), [True, True, True, False, True, True, True, True])
    #                                              window t-1 … t+2; reaching a span exactly counts as touching
    np.testing.assert_array_equal(clear(t, SPANS, 1, 2), [True, True, False, False, False, True, False, True])


def test_clear_long_window_around_a_short_span() -> None:
    assert not clear(50.5, SPANS, 5, 5)
    assert clear(35.0, SPANS, 5, 5)
    assert clear(35.0, [])
    assert not clear(np.nan, SPANS)


def test_blank() -> None:
    x = np.arange(1, 601).reshape(2, 300)  # 2 channels, 30 s at 10 Hz, starts at 5 s
    out = blank(x, SPANS, 10.0, t0=5.0)
    gone = np.zeros(300, bool)
    gone[50:150] = True  # 10.0 <= t < 20.0; the second span lies outside
    np.testing.assert_array_equal(out == 0, np.tile(gone, (2, 1)))
    np.testing.assert_array_equal(out[:, ~gone], x[:, ~gone])
    assert (x > 0).all() and out.dtype == x.dtype  # input unchanged


def test_blank_edges_and_value() -> None:
    out = blank(np.zeros(100), [(-5, 0.3), (9.8, 40), (-9, -8)], 10.0, value=np.nan)
    np.testing.assert_array_equal(np.flatnonzero(np.isnan(out)), [0, 1, 2, 98, 99])


def test_errors() -> None:
    with pytest.raises(ValueError, match="ends before"):
        clear(0, [(2, 1)])
    with pytest.raises(ValueError, match="ends before"):
        blank(np.zeros(5), [(2, 1)], 1)
    with pytest.raises(ValueError, match="0 or more"):
        clear(0, SPANS, -1)
