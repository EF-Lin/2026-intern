from __future__ import annotations

import io
from typing import Optional, Self

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from dascore import Patch
from matplotlib.image import AxesImage
from mpl_toolkits.axes_grid1 import make_axes_locatable
from PIL import Image
from tqdm import tqdm

from midas.analysis.water import Water
from midas.plot.common import grid, save_figure, titles
from midas.utils import check_file, mkdir, patch2figdata


def single_waterfall(
    ax: plt.Axes,
    pa: Patch,
    *,
    scale: float | tuple = 0.95,
    cmap: str = "seismic",
    cname: str = "Amplitude",
    xname: str = "Time (UTC)",
    yname: str = "depth",
    title: str = "Waterfall Plot",
) -> plt.Axes:
    data, extent, norm = patch2figdata(pa, scale=scale)

    # imshow
    im = ax.imshow(
        data,
        extent=extent,
        aspect="auto",
        cmap=cmap,
        origin="upper",
        norm=norm,
        interpolation="antialiased",
    )

    # Colour-bar
    divider = make_axes_locatable(ax)
    cax = divider.append_axes("right", size="1%", pad=0.05)
    cbar = ax.get_figure().colorbar(im, cax=cax)
    cbar.set_label(cname, rotation=270, labelpad=15)

    # X
    ax.xaxis_date()
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    ax.set_xlabel(xname)

    # Y
    ax.set_ylabel(yname)

    # title
    ax.set_title(title)

    return ax


def section(
    ax: plt.Axes,
    data: np.ndarray,
    t: np.ndarray,
    depth: np.ndarray,
    *,
    limit: float,
    cmap: str = "seismic",
    interpolation: str = "nearest",
) -> AxesImage:
    """
    Draw a plain array (channel, sample) as a depth-time section on an existing panel; for figures made of many panels.

    ``t`` can be any evenly spaced numbers, e.g. seconds after an event; ``depth`` may increase or decrease along the
    array, the deepest channel is always at the bottom. Colours run from ``-limit`` to ``limit``. No labels, title or
    colour bar: add them to ``ax``, or use the returned image for ``fig.colorbar``. For a Patch with UTC times use `Fall`.
    """
    data, t, depth = np.asarray(data), np.asarray(t, dtype=float), np.asarray(depth, dtype=float)
    if data.shape != (len(depth), len(t)):
        raise ValueError(f"data must be (depth, time) = {(len(depth), len(t))}, got {data.shape}")
    for name, x in (("t", t), ("depth", depth)):
        step = np.diff(x)
        if len(x) < 2 or step[0] == 0 or not np.allclose(step, step.mean(), rtol=0.01, atol=0):
            raise ValueError(f"{name} must be evenly spaced")
    extent = (t[0], t[-1], depth[-1], depth[0])
    im = ax.imshow(data, aspect="auto", cmap=cmap, vmin=-limit, vmax=limit, extent=extent, interpolation=interpolation)
    ax.set_ylim(depth.max(), depth.min())
    return im


class Fall:
    """
    ### Plot Waterfall figure
    #### input
    - pa: data, Patch

    #### method
    set_plot: plot

    - title: figure title, list or string
    - figsize: single figure size, tuple
    - scale: color bar limit, float or tuple
    - cmap: default value "seismic", string
    - cname: color bar name, string
    - xname: x-axis name, string
    - yname: y-axis name, string

    gif: generate gif
    - title: figure title, string
    - figsize: single figure size, tuple
    - scale: color bar limit, float or tuple
    - cmap: default value "seismic", string
    - cname: color bar name, string
    - xname: x-axis name, string
    - yname: y-axis name, string

    waterfall_plot: show plot

    waterfall_save: save png figure

    """

    def __init__(
        self,
        pa: Patch | list[Patch],
    ):
        self.pa = pa if isinstance(pa, list) else [pa]
        self.pa_len = len(self.pa)

    def __str__(self):
        return f"{self.pa_len} Patches inside."

    def set_plot(
        self,
        vertical: bool = True,
        figsize: Optional[tuple[int, int]] = (24, 6),
        title: Optional[list[str]] | str = None,
        **kwargs,
    ) -> Self:
        fig_title = titles(title, self.pa_len, "Waterfall Plot")
        nrows, ncols = grid(self.pa_len, vertical)

        fs = (figsize[0] * ncols, figsize[1] * nrows)
        self.fig, self.ax = plt.subplots(nrows=nrows, ncols=ncols, figsize=fs)
        ax_flat = np.atleast_1d(self.ax).flatten()

        for ax, pa, ti in zip(ax_flat, self.pa, fig_title):
            single_waterfall(ax, pa, title=ti, **kwargs)

        for ax in ax_flat[self.pa_len :]:
            ax.set_visible(False)

        self.fig.tight_layout()
        return self

    def gif(
        self,
        d: int = 10,
        jump: int = 100,
        dpi: int = 200,
        frame: int = 100,
        savimg: bool = False,
        filename: str = "Figure_gif",
        **kwargs,
    ) -> Self:
        """
        d: sec
        jump, frame: ms
        """
        start = [pa.attrs.time_min for pa in self.pa]
        end = [pa.attrs.time_max - np.timedelta64(d, 's') for pa in self.pa]

        wa_li = [Water(pa) for pa in self.pa]

        path = mkdir("./image")
        if savimg:
            k = 0
            folder = mkdir(f"{path}/{filename}")

        imgs = []
        i = start[0]
        pbar = tqdm(
            total=int((min(end) - min(start)).astype("timedelta64[ms]").astype(int) / jump) + 1,
            desc="Generating GIF images",
        )
        while i <= min(end):
            self.pa = [wa.select(r=(t, t + np.timedelta64(d, 's'))) for wa, t in zip(wa_li, start)]
            self.set_plot(**kwargs)
            buff = io.BytesIO()
            self.fig.savefig(buff, format="jpg", dpi=dpi)
            buff.seek(0)
            imgs.append(Image.open(buff).convert("RGB"))
            if savimg:
                self.waterfall_save(folder=folder, filename=str(k), dpi=dpi)
                k += 1
            else:
                plt.close(self.fig)

            start = [j + np.timedelta64(jump, 'ms') for j in start]
            i = min(start)
            pbar.update(1)

        pbar.close()
        self.pa = [wa.pa for wa in wa_li]

        imgs[0].save(
            check_file(f"{path}/{filename}.gif"),
            format="GIF",
            save_all=True,
            append_images=imgs[1:],
            duration=frame,
            loop=0,
        )
        return self

    def waterfall_plot(self) -> Self:
        plt.show()
        return self

    def waterfall_save(
        self,
        folder: str = "image/",
        dpi: int = 200,
        filename: str = "Figure",
    ) -> Self:
        save_figure(self.fig, folder, filename, dpi)
        return self
