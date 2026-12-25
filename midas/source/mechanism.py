"""
Double-couple focal mechanisms: moment tensor, radiation, nodal planes, principal axes, difference of two mechanisms.

Axes: x north, y east, z down. All angles in degrees. Strike / dip / rake as in Aki & Richards; azimuth clockwise from
north, source -> receiver; take-off angle from straight down (up-going > 90).
"""

import numpy as np


def moment_tensor(strike: float | np.ndarray, dip: float | np.ndarray, rake: float | np.ndarray) -> np.ndarray:
    """Unit double couple(s), shape (..., 3, 3), for scalars or arrays of the same shape."""
    s, d, r = (np.radians(np.asarray(a, dtype=float)) for a in (strike, dip, rake))
    m = np.zeros(np.broadcast_shapes(s.shape, d.shape, r.shape) + (3, 3))
    along, up = np.cos(r), np.sin(r)  # slip along the strike and up the dip
    m[..., 0, 0] = -(np.sin(d) * along * np.sin(2 * s) + np.sin(2 * d) * up * np.sin(s) ** 2)
    m[..., 1, 1] = np.sin(d) * along * np.sin(2 * s) - np.sin(2 * d) * up * np.cos(s) ** 2
    m[..., 2, 2] = np.sin(2 * d) * up
    m[..., 0, 1] = m[..., 1, 0] = np.sin(d) * along * np.cos(2 * s) + 0.5 * np.sin(2 * d) * up * np.sin(2 * s)
    m[..., 0, 2] = m[..., 2, 0] = -(np.cos(d) * along * np.cos(s) + np.cos(2 * d) * up * np.sin(s))
    m[..., 1, 2] = m[..., 2, 1] = -(np.cos(d) * along * np.sin(s) - np.cos(2 * d) * up * np.cos(s))
    return m


def _directions(azimuth, takeoff) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Unit vectors (ray, 3): along the ray, SV (towards larger take-off angle), SH (clockwise)."""
    a, t = np.broadcast_arrays(np.radians(np.atleast_1d(azimuth)), np.radians(np.atleast_1d(takeoff)))
    ray = np.stack([np.sin(t) * np.cos(a), np.sin(t) * np.sin(a), np.cos(t)], -1)
    sv = np.stack([np.cos(t) * np.cos(a), np.cos(t) * np.sin(a), -np.sin(t)], -1)
    sh = np.stack([-np.sin(a), np.cos(a), np.zeros_like(a)], -1)
    return ray, sv, sh


def radiation(m: np.ndarray, azimuth, takeoff, takeoff_s=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Far-field amplitude factors (P, SV, SH) of moment tensor(s) ``m`` (..., 3, 3), each of shape (..., ray).

    P: outward positive. SV: positive towards larger take-off angle. SH: positive clockwise seen from above.
    ``azimuth`` and ``takeoff`` are numbers or one value per ray; ``takeoff_s`` is the angle of the S ray if it differs.
    """
    p, _, _ = _directions(azimuth, takeoff)
    s, sv, sh = _directions(azimuth, takeoff if takeoff_s is None else takeoff_s)
    return tuple(np.einsum("ki,...ij,kj->...k", a, m, b) for a, b in ((p, p), (sv, s), (sh, s)))


def frame(m: np.ndarray) -> np.ndarray:
    """Principal directions of moment tensor(s) as a right-handed frame (..., 3, 3); columns T, N, P."""
    _, v = np.linalg.eigh(m)  # eigenvalues ascending: P, N, T
    v = v[..., ::-1]
    return v * np.sign(np.linalg.det(v))[..., None, None]


def kagan(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """
    Smallest rotation (degrees, 0 to 120) that turns one double couple into the other.

    Takes the frames, ``kagan(frame(m1), frame(m2))``, so that a frame can be reused in many comparisons.
    """
    d = np.einsum("...ji,...ji->...i", a, b)
    # a double couple looks the same after half a turn around T, N or P
    turns = np.array([(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)], dtype=float)
    return np.degrees(np.arccos(np.clip((d @ turns.T - 1) / 2, -1, 1))).min(-1)


def nodal_planes(m: np.ndarray) -> list[tuple[float, float, float]]:
    """Both (strike, dip, rake) of the best double couple of one moment tensor; strike 0-360, dip 0-90."""
    _, v = np.linalg.eigh(m)
    t, p = v[:, 2], v[:, 0]
    out = []
    for normal, slip in (((t + p), (t - p)), ((t - p), (t + p))):
        n, u = normal / np.sqrt(2), slip / np.sqrt(2)
        if n[2] > 0:  # the normal points up, so that u is the slip of the hanging wall
            n, u = -n, -u
        dip = np.degrees(np.arccos(np.clip(-n[2], -1, 1)))
        strike = np.arctan2(-n[0], n[1])
        along = np.array([np.cos(strike), np.sin(strike), 0.0])
        rake = np.degrees(np.arctan2(u @ np.cross(n, along), u @ along))
        out.append((float(np.degrees(strike) % 360), float(dip), float(rake)))
    return out


def principal_axes(m: np.ndarray) -> dict[str, tuple[float, float]]:
    """{"P", "N", "T": (azimuth 0-360, plunge below the horizontal 0-90)} of one moment tensor."""
    _, v = np.linalg.eigh(m)
    out = {}
    for name, x in zip("PNT", v.T):
        x = x if x[2] >= 0 else -x
        azimuth = np.degrees(np.arctan2(x[1], x[0])) % 360
        out[name] = (float(azimuth), float(np.degrees(np.arcsin(np.clip(x[2], -1, 1)))))
    return out
