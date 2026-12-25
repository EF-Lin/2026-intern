"""
`bandpass`: the one bandpass filter of the project (Water.process, Finger.process and the web export all call it).
`bridge`: replace an instrument pulse by a straight line, before filtering.
"""

import numpy as np
from scipy.signal import butter, sosfiltfilt

CORNERS = 4  # Butterworth order of each pass (zero phase runs it twice)


def bandpass(data: np.ndarray, fs: float, frequency: tuple[float, float], *, axis: int = -1, corners: int = CORNERS) -> np.ndarray:
    """
    Zero-phase Butterworth bandpass along `axis` (forward + backward, so arrivals are not delayed).

    Same design as dascore's `Patch.pass_filter` (4 corners, `sosfiltfilt`); float32 input is filtered in float32 like
    dascore does, everything else in float64.
    """
    sos = butter(corners, frequency, "bandpass", fs=fs, output="sos")
    if np.asarray(data).dtype == np.float32:
        sos = sos.astype(np.float32)
    return sosfiltfilt(sos, data, axis=axis)


def bridge(data: np.ndarray, sample: int, *, before: int = 2, after: int = 2, axis: int = -1) -> np.ndarray:
    """
    Replace samples ``sample - before`` … ``sample + after`` by a straight line between the two samples next to them.

    For an instrument pulse that hits all channels at the same sample. Do this before `bandpass`, which would smear the
    pulse over its surroundings. Returns a new array: float32 stays float32, everything else becomes float64.
    """
    x = np.asarray(data)
    x = np.moveaxis(x.astype(np.float32 if x.dtype == np.float32 else np.float64), axis, -1)  # astype copies
    if before < 0 or after < 0:
        raise ValueError("before and after must be 0 or more")
    lo, hi = sample - before - 1, sample + after + 1  # the samples the line is drawn between
    if lo < 0 or hi >= x.shape[-1]:
        raise ValueError(f"no sample on both sides of the bridge: needs {lo} and {hi}, data has {x.shape[-1]} samples")
    w = np.arange(1, hi - lo, dtype=x.dtype) / (hi - lo)
    x[..., lo + 1:hi] = x[..., lo, None] * (1 - w) + x[..., hi, None] * w
    return np.moveaxis(x, -1, axis)
