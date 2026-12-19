"""Helpers shared by the plot classes (Fall, Folk, Wiggle, Finger)."""

from math import ceil
from typing import Optional

import matplotlib.pyplot as plt

from midas.utils import check_file, mkdir


def titles(title: Optional[list[str] | str], n: int, default: str) -> list[str]:
    """One title per panel: a string is repeated, a list is used as is, None gives `default` on every panel."""
    if isinstance(title, str):
        return [title] * n
    return list(title) if title else [default] * n


def grid(n: int, vertical: bool = True) -> tuple[int, int]:
    """(nrows, ncols) of a near-square panel grid for n panels; vertical=False swaps them."""
    ncols = int(n**0.5)
    nrows = int(ceil(n / ncols))
    return (nrows, ncols) if vertical else (ncols, nrows)


def save_figure(fig: plt.Figure, folder: str, filename: str, dpi: int) -> str:
    """Save `fig` as <folder>/<filename>.png (never overwrites: ' (1)' is appended), close it, return the path."""
    path = check_file(f"{mkdir(folder)}/{filename}.png")
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path
