import os

import pytest

from midas.door.search import ARCHIVE_FILENAME, Search

DAY = os.path.join("data", "20260708")  # local MiniSEED (gitignored)


def local(num: int) -> str:
    return os.path.join(DAY, f"TW.{num:05d}..S.D.2026.189")


@pytest.fixture
def sear() -> Search:
    if not os.path.isdir(DAY):
        pytest.skip(f"local data folder {DAY} not present")
    return Search(folder=DAY)  # day from the folder name


@pytest.mark.parametrize("n", [55, 123, 1567])
def test_find(sear: Search, n: int) -> None:
    assert sear.find(n) == local(n)


@pytest.mark.parametrize("n, count", [(55, 2), (123, 5), (1567, 3)])
def test_multi_find(sear: Search, n: int, count: int) -> None:
    assert sear.multi_find(n, count) == [local(n + i) for i in range(count)]


@pytest.fixture
def fake_folder(tmp_path):
    for name in ["TW.00010..S.D.2026.189", "TW.00010..S.D.2026.209", "TW.00010..S.D.2025.009", "TW.00011..S.D.2025.009"]:
        (tmp_path / name).touch()
    return tmp_path


def test_default_filename(fake_folder) -> None:
    se = Search(folder=str(fake_folder), date="2026-07-08")
    assert se.find(10).endswith("TW.00010..S.D.2026.189")


def test_no_day_is_an_error(fake_folder) -> None:
    with pytest.raises(ValueError, match="YYYYMMDD"):
        Search(folder=str(fake_folder))


def test_day_from_folder_name(tmp_path) -> None:
    day = tmp_path / "20260728"
    day.mkdir()
    (day / "TW.00010..S.D.2026.209").touch()
    se = Search(folder=str(day))
    assert (se.year, se.julday, str(se.date)) == (2026, 209, "2026-07-28")
    assert se.find(10).endswith("TW.00010..S.D.2026.209")
    assert Search(folder=str(day), date="2026-07-08").julday == 189  # an explicit date wins


def test_year_julday(fake_folder) -> None:
    se = Search(folder=str(fake_folder), year=2025, julday=9)
    assert [p[-22:] for p in se.multi_find(10, 2)] == ["TW.00010..S.D.2025.009", "TW.00011..S.D.2025.009"]
    assert [p[-22:] for p in se.multi_find(10, 1)] == ["TW.00010..S.D.2025.009"]


@pytest.mark.parametrize(
    "date",
    [
        __import__("datetime").date(2026, 7, 28),
        __import__("obspy").UTCDateTime(2026, 7, 28, 12, 0, 0),
    ],
)
def test_date(fake_folder, date) -> None:
    se = Search(folder=str(fake_folder), date=date)
    assert se.find(10).endswith("TW.00010..S.D.2026.209")


def test_fixed_filename_still_works(fake_folder) -> None:
    se = Search(folder=str(fake_folder), filename="TW.{num}..S.D.2026.209", year=1999, julday=1)
    assert se.find(10).endswith("TW.00010..S.D.2026.209")


def test_missing_with_date(fake_folder) -> None:
    se = Search(folder=str(fake_folder), year=2024, julday=1)
    with pytest.raises(FileNotFoundError):
        se.find(10)
    with pytest.raises(FileNotFoundError):
        se.multi_find(10, 1)


def test_missing_folder(tmp_path) -> None:
    with pytest.raises(FileNotFoundError):
        Search(folder=str(tmp_path / "nope"))


def test_archive_subfolders(tmp_path) -> None:
    for num in ("00010", "00011"):
        d = tmp_path / "2026" / "TW" / num / "S.D"
        d.mkdir(parents=True)
        (d / f"TW.{num}..S.D.2026.189").touch()
    se = Search(folder=str(tmp_path), filename=ARCHIVE_FILENAME, year=2026, julday=189)
    assert se.find(10) == str(tmp_path / "2026" / "TW" / "00010" / "S.D" / "TW.00010..S.D.2026.189")
    assert len(se.multi_find(10, 2)) == 2
    with pytest.raises(FileNotFoundError, match="00012"):
        se.multi_find(10, 3)


def test_multi_find_count_is_number_of_files(fake_folder) -> None:
    se = Search(folder=str(fake_folder), year=2025, julday=9)
    for count in (1, 2):
        assert len(se.multi_find(10, count)) == count
    with pytest.raises(ValueError):
        se.multi_find(10, 0)
