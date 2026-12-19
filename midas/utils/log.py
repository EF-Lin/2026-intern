"""
Logging setup for the entry point (`midas` command, midas/__main__.py).

Modules under midas/ only do `logger = logging.getLogger(__name__)` and never configure logging themselves;
the command line calls `start_log()` once.
"""

import logging
from pathlib import Path

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
DATEFMT = "%Y-%m-%d %H:%M:%S"
# Third-party loggers that flood DEBUG / INFO (font lookup, JIT, HTTP, image plugins).
NOISY = ("matplotlib", "numba", "urllib3", "PIL", "fsspec", "h5py")


def start_log(level: int | str = logging.INFO, filename: str | Path | None = None) -> logging.Logger:
    """
    Log to stderr (and to `filename`, appended, when given). Calling it again replaces the earlier setup.
    Third-party loggers in NOISY stay at WARNING even when level is DEBUG.
    """
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if filename:
        Path(filename).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(filename, mode="a", encoding="utf-8"))
    logging.basicConfig(level=level, format=FORMAT, datefmt=DATEFMT, handlers=handlers, force=True)
    for name in NOISY:
        logging.getLogger(name).setLevel(logging.WARNING)
    return logging.getLogger()
