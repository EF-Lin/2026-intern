"""
Line up the channels of a borehole for a wave of a given speed. The sum (or mean) over the lined-up channels is the beam:
``align(data, delay, fs).mean(0)`` is large when a wave with that speed and direction passes.

`separate_updown` splits the whole wavefield into up- and down-going parts; this module tests one speed at a time.
"""

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft, rfftfreq


def depth_delay(depth: np.ndarray, slowness: float | np.ndarray) -> np.ndarray:
    """
    Seconds an up-going wave needs from the deepest channel to every depth.

    ``slowness`` is in s/m (1 / apparent velocity), one number or one value per channel. Depth (m) may increase or
    decrease along the array. For a down-going wave use the result with a minus sign.
    """
    z = np.asarray(depth, dtype=float)
    p = np.broadcast_to(np.asarray(slowness, dtype=float), z.shape)
    c = np.r_[0.0, np.cumsum((p[1:] + p[:-1]) / 2 * np.diff(z))]
    return c[np.argmax(z)] - c


def align(data: np.ndarray, delay: np.ndarray, fs: float, *, wrap: bool = False) -> np.ndarray:
    """
    Shift every channel of ``data`` (channel, sample) earlier by ``delay`` seconds (negative = later), so that a wave
    arriving ``delay`` late lines up. Shifts are exact to a fraction of a sample (phase shift in the frequency domain).

    What moves in at the ends is 0. ``wrap=True`` lets the samples that leave at one end come back at the other, like a
    plain FFT shift.
    """
    x = np.asarray(data, dtype=float)
    t = np.asarray(delay, dtype=float)
    if x.ndim != 2 or t.shape != x.shape[:1]:
        raise ValueError(f"need data (channel, sample) and one delay per channel, got {x.shape} and {t.shape}")
    n = x.shape[1]
    size = n if wrap else next_fast_len(n + int(np.ceil(np.abs(t).max(initial=0.0) * fs)) + 1, real=True)
    shift = np.exp(2j * np.pi * rfftfreq(size, 1 / fs) * t[:, None])
    return irfft(rfft(x, size) * shift, size)[:, :n]


def semblance(aligned: np.ndarray, window: int) -> np.ndarray:
    """
    How alike the lined-up channels are, for every sample: 1 = all the same, about 1 / channels = unrelated noise.

    Energy of the sum over the channels divided by (channels x summed energy), both over ``window`` samples: sample
    ``i`` uses ``i - window // 2`` … ``i - window // 2 + window - 1``. 0 where there is no signal at all.
    """
    x = np.asarray(aligned, dtype=float)
    if not 1 <= window <= x.shape[1]:
        raise ValueError(f"window must be 1 to {x.shape[1]} samples, got {window}")
    box = np.ones(window)
    top = np.convolve(x.sum(0) ** 2, box, "same")
    bottom = len(x) * np.convolve((x**2).sum(0), box, "same")
    return np.divide(top, bottom, out=np.zeros_like(top), where=bottom > 0)
