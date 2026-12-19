"""Water: the cut / process chain on a Patch (demean, detrend, taper, the project's bandpass)."""

from __future__ import annotations

from typing import Any, Optional, Self

import numpy as np
from dascore import Patch

from midas.analysis.filter import bandpass
from midas.utils import time_range


class Water:
    """
    ### Cut and Process Patch
    #### input
    - pa: data, Patch.

    #### method
    cut: cut patch within a certain time range
    - r: time range, (Any, Any)

    select: return patch within a certain time range
    - r: time range, (Any, Any)

    process: process patch
    - taper: taper time, float
    - frequency: filter frequency, tuple
    """

    def __init__(
        self,
        pa: Patch,
    ):
        self.pa: Patch = pa
        self.shape = self.pa.data.shape

    def __str__(self):
        return f"{self.shape[0]}x{self.shape[1]} Array"

    def cut(self, r: tuple[Any, Any]) -> Self:
        self.r = time_range(r)
        self.pa = self.pa.select(time=self.r)
        return self

    def select(self, r: tuple[Any, Any] = None) -> Patch:
        r = time_range(r)
        return self.pa.select(time=(r[0], r[1]))

    def process(
        self,
        taper: float = 0.01,
        frequency: Optional[tuple[int, int]] = (1, 20),
    ) -> Self:
        pa = (
            self.pa.detrend(dim="time", type="constant")  # demean
            .detrend(dim="time", type="linear")  # linear
            .taper(time=taper)  # taper
        )
        if frequency is not None:  # the project's one bandpass (midas/analysis/filter.py), zero phase
            fs = 1 / float(pa.coords.step("time") / np.timedelta64(1, "s"))
            pa = pa.new(data=bandpass(pa.data, fs, frequency, axis=pa.get_axis("time")))
        self.pa = pa
        return self
