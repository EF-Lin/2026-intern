"""Command line: `uv run midas <task> [<task> ...]` (or `python -m midas ...`). Tasks are in midas/tasks.py."""

import argparse
import inspect
import sys

from midas.tasks import TASKS
from midas.utils import load_config, start_log


def _parser() -> argparse.ArgumentParser:
    lines = [f"  {name:10s} {next(iter((inspect.getdoc(func) or '').splitlines()), '')}" for name, func in TASKS.items()]
    p = argparse.ArgumentParser(
        prog="midas",
        description="Run MiDAS processing tasks with the settings in config.toml. Outputs go to image/, picks/ and web/data/ under the working directory.",
        epilog="tasks:\n" + "\n".join(lines),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("tasks", nargs="+", choices=list(TASKS), metavar="task", help="one or more tasks, run in the given order")
    p.add_argument("-c", "--config", default="config.toml", help="settings file (default: ./config.toml)")
    p.add_argument("--folder", help="data folder instead of [search] folder; a YYYYMMDD folder name gives the day")
    p.add_argument("--date", help="day of the data (YYYY-MM-DD) instead of [search] date / the folder name")
    p.add_argument("--log", help="also append the log to this file")
    p.add_argument("-v", "--verbose", action="store_true", help="DEBUG messages")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    start_log(level="DEBUG" if args.verbose else "INFO", filename=args.log)
    cfg = load_config(args.config)
    if args.folder:  # another folder: its own date (from the name or --date), never the config's
        cfg["search"] = cfg["search"] | {"folder": args.folder}
        cfg["search"].pop("date", None)
    if args.date:
        cfg["search"] = cfg["search"] | {"date": args.date}
    for name in args.tasks:
        TASKS[name](cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
