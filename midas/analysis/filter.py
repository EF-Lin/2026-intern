"""The one bandpass filter of the project: Water.process, Finger.process and the web export all call `bandpass`."""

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
