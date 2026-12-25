"""Leave out given time spans. A span is (start, end) in seconds, on the same clock as the times it is compared with."""

from collections.abc import Iterable

import numpy as np

Spans = Iterable[tuple[float, float]]


def _checked(spans: Spans) -> list[tuple[float, float]]:
    out = [(float(a), float(b)) for a, b in spans]
    if wrong := [s for s in out if not s[0] <= s[1]]:
        raise ValueError(f"span ends before it starts: {wrong}")
    return out


def clear(times: float | np.ndarray, spans: Spans, before: float = 0.0, after: float = 0.0) -> np.ndarray:
    """True for every time whose window ``time - before`` … ``time + after`` does not touch any span (ends included)."""
    if before < 0 or after < 0:
        raise ValueError("before and after must be 0 or more")
    t = np.asarray(times, dtype=float)
    ok = np.isfinite(t)
    for a, b in _checked(spans):
        ok &= (t + after < a) | (t - before > b)
    return ok


def blank(data: np.ndarray, spans: Spans, fs: float, *, t0: float = 0.0, value: float = 0) -> np.ndarray:
    """
    Copy of ``data`` (…, sample) in which the samples with ``start <= time < end`` of every span are ``value``.

    ``t0`` is the time of the first sample. Spans may lie partly or completely outside the data.
    """
    x = np.array(data)
    for a, b in _checked(spans):
        i, j = (int(np.clip(np.ceil(round((t - t0) * fs, 6)), 0, x.shape[-1])) for t in (a, b))
        x[..., i:j] = value
    return x
