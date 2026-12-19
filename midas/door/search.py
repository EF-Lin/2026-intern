import datetime
import os
import re
from typing import Optional, Union

from obspy import UTCDateTime

DEFAULT_FILENAME = "TW.{num}..S.D.{year}.{julday}"
# layout of the MiDAS SeisComP archive on the data server, relative to the archive root
ARCHIVE_FILENAME = "{year}/TW/{num}/S.D/TW.{num}..S.D.{year}.{julday}"


def _resolve_date(folder: str, date, year: Optional[int], julday: Optional[int]) -> datetime.date:
    if date is not None:
        if isinstance(date, UTCDateTime):
            return date.date
        if isinstance(date, datetime.datetime):
            return date.date()
        if isinstance(date, datetime.date):
            return date
        return datetime.date.fromisoformat(str(date))
    if year is not None and julday is not None:
        return datetime.date(year, 1, 1) + datetime.timedelta(days=julday - 1)
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", os.path.basename(folder))
    if m:
        return datetime.date(*map(int, m.groups()))
    raise ValueError(f"no day for {folder}: pass date= (or year= and julday=), or name the folder YYYYMMDD")


class Search:
    """
    Locate channel files in ``folder``.

    ``filename`` is a template; supported placeholders are ``{num}`` (channel, 5 digits),
    ``{year}`` (4 digits) and ``{julday}`` (day of year, 3 digits). Placeholders that are
    absent are simply ignored, so a fixed name like ``"TW.{num}..S.D.2026.209"`` still works.
    The template may contain sub-folders (``/``), e.g. ``ARCHIVE_FILENAME`` for the server archive
    where every channel has its own folder.
    The day comes from, in this order: ``date`` (date / datetime / UTCDateTime / "YYYY-MM-DD" string), ``year`` +
    ``julday``, or a ``YYYYMMDD`` folder name (e.g. ``data/20260708``). There is no default day: without any of
    them a ValueError is raised, so a folder of one day is never read with another day's file names.
    """

    def __init__(
        self,
        *,
        folder: str,
        filename: Optional[str] = DEFAULT_FILENAME,
        date: Optional[Union[datetime.date, UTCDateTime, str]] = None,
        year: Optional[int] = None,
        julday: Optional[int] = None,
    ):
        self.folder = os.path.normpath(folder)
        if not os.path.isdir(self.folder):
            raise FileNotFoundError(f"folder {self.folder} does not exist")
        self.filename = DEFAULT_FILENAME if filename is None else filename
        self.date = _resolve_date(self.folder, date, year, julday)
        self.year = self.date.year
        self.julday = self.date.timetuple().tm_yday

    def _name(self, number: int) -> str:
        return (
            self.filename.replace("{num}", f"{number:05d}")
            .replace("{year}", f"{self.year:04d}")
            .replace("{julday}", f"{self.julday:03d}")
        )

    def path(self, number: int) -> str:
        """Path of a channel's file, whether or not it exists (use `find` to require it)."""
        return os.path.normpath(os.path.join(self.folder, self._name(number)))

    def find(self, number: int) -> str:
        path = self.path(number)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"{self._name(number)} does not exist in {self.folder}")
        return path

    def multi_find(self, number: int, count: int) -> list[str]:
        """
        Return the files of `count` channels: number, number + 1, ..., number + count - 1.
        Raises FileNotFoundError listing every missing channel.
        """
        if count < 1:
            raise ValueError(f"count must be >= 1, got {count}")
        paths = [self.path(n) for n in range(number, number + count)]
        missing = [p for p in paths if not os.path.isfile(p)]
        if missing:
            raise FileNotFoundError(f"{len(missing)} file(s) missing in {self.folder}: {[os.path.relpath(p, self.folder) for p in missing]}")
        return paths
