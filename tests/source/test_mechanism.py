import numpy as np
import pytest
from obspy.imaging.beachball import aux_plane
from obspy.imaging.scripts.mopad import MomentTensor

from midas.source import frame, kagan, moment_tensor, nodal_planes, principal_axes, radiation

RNG = np.random.default_rng(0)
N = 200
S, D, R = RNG.uniform(0, 360, N), RNG.uniform(5, 85, N), RNG.uniform(-175, 175, N)
M = moment_tensor(S, D, R)


def test_moment_tensor_against_obspy() -> None:
    for i in range(20):
        np.testing.assert_allclose(M[i], np.asarray(MomentTensor([S[i], D[i], R[i]]).get_M()), atol=1e-6)
    np.testing.assert_allclose(moment_tensor(S[3], D[3], R[3]), M[3])  # scalars


def test_radiation_against_textbook_formulas() -> None:
    """Aki & Richards (2002), eqs. 4.89 to 4.91."""
    az, to = RNG.uniform(0, 360, 30), RNG.uniform(0, 180, 30)
    f = np.radians(az - S[:, None])
    i, d, r = np.radians(to), np.radians(D)[:, None], np.radians(R)[:, None]
    sin, cos = np.sin, np.cos
    p = (cos(r) * sin(d) * sin(i) ** 2 * sin(2 * f) - cos(r) * cos(d) * sin(2 * i) * cos(f)
         + sin(r) * sin(2 * d) * (cos(i) ** 2 - sin(i) ** 2 * sin(f) ** 2) + sin(r) * cos(2 * d) * sin(2 * i) * sin(f))
    sv = (sin(r) * cos(2 * d) * cos(2 * i) * sin(f) - cos(r) * cos(d) * cos(2 * i) * cos(f)
          + 0.5 * cos(r) * sin(d) * sin(2 * i) * sin(2 * f) - 0.5 * sin(r) * sin(2 * d) * sin(2 * i) * (1 + sin(f) ** 2))
    sh = (cos(r) * cos(d) * cos(i) * sin(f) + cos(r) * sin(d) * sin(i) * cos(2 * f)
          + sin(r) * cos(2 * d) * cos(i) * cos(f) - 0.5 * sin(r) * sin(2 * d) * sin(i) * sin(2 * f))
    for got, expected in zip(radiation(M, az, to), (p, sv, sh)):
        np.testing.assert_allclose(got, expected, atol=1e-12)


def test_radiation_separate_s_ray_and_scalars() -> None:
    p, sv, sh = radiation(M[0], 40, 120, 130)
    assert p.shape == sv.shape == sh.shape == (1,)
    assert p == radiation(M[0], 40, 120)[0]
    assert (sv, sh) == radiation(M[0], 40, 130)[1:]
    np.testing.assert_allclose(radiation(moment_tensor(0, 45, 90), 0, 180)[0], 1)  # thrust: ground above moves up


def test_nodal_planes() -> None:
    for i in range(N):
        planes = nodal_planes(M[i])
        for q in planes:
            np.testing.assert_allclose(moment_tensor(*q), M[i], atol=1e-9)
        other = aux_plane(S[i], D[i], R[i])  # obspy: the second plane
        assert min(np.abs(moment_tensor(*other) - moment_tensor(*q)).max() for q in planes) < 1e-6
        assert min(abs(np.array(q[:2]) - (S[i], D[i])).max() for q in planes) < 1e-6
        assert min(abs(np.array(q[:2]) - other[:2]).max() for q in planes) < 1e-4


def _rotation(axis: np.ndarray, degrees: float) -> np.ndarray:
    x, y, z = axis / np.linalg.norm(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    a = np.radians(degrees)
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def test_kagan() -> None:
    f = frame(M)
    np.testing.assert_allclose(kagan(f, f), 0, atol=1e-5)
    np.testing.assert_allclose(np.linalg.det(f), 1)
    for i, angle in enumerate((1, 10, 27, 44)):  # below 45 degrees the rotation itself is always the smallest one
        q = _rotation(RNG.normal(size=3), angle)
        assert kagan(f[i], frame(q @ M[i] @ q.T)) == pytest.approx(angle, abs=1e-6)
    many = kagan(f[:, None], f[None])
    assert many.shape == (N, N) and many.max() <= 120 + 1e-9
    np.testing.assert_allclose(many, many.T, atol=1e-5)


def test_principal_axes() -> None:
    a = principal_axes(moment_tensor(0, 45, 90))  # thrust, fault dips east
    assert a["T"][1] == pytest.approx(90)
    assert a["P"][0] % 180 == pytest.approx(90) and a["P"][1] == pytest.approx(0, abs=1e-9)
    a = principal_axes(moment_tensor(0, 90, 0))  # left-lateral on a vertical north-south fault
    assert a["T"][0] % 180 == pytest.approx(45) and a["P"][0] % 180 == pytest.approx(135)
    assert a["N"][1] == pytest.approx(90)
