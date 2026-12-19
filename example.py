"""
Library usage example: the main shock of 2026-07-08 on borehole A (downward leg), step by step.

Run from the repo root (needs data/20260708): uv run python example.py
Figures go to image/ (never overwritten). The same steps with settings from config.toml are the `fk` / `draw`
tasks in midas/tasks.py (uv run midas fk draw).
"""

import logging

from midas.analysis import Water
from midas.door import Search, load_mini, transfer
from midas.plot import Fall, Finger, Folk
from midas.utils import start_log, timer

MAIN = "2026-07-08T15:47:32"  # [events] main in config.toml
CUT = 10  # seconds on each side of MAIN
PAD = 30  # extra seconds read so the filter edges fall outside the window
BAND = (1, 20)  # Hz, [processing] frequency

logger = logging.getLogger("example")


@timer
def main() -> None:
    se = Search(folder="data/20260708")  # the day comes from the folder name

    # borehole A, downward leg: channels 1208-1378, ≈ 4.09 m apart
    st = load_mini(se.multi_find(1208, 171), (MAIN, CUT), pad=PAD)
    pa, (first, last) = transfer(st, spacing=4.09)
    pa = Water(pa).process(frequency=BAND).cut((MAIN, CUT)).pa

    stamp = MAIN.replace(":", "")
    Fall(pa).set_plot(figsize=(18, 6), title=f"Hole A {first}-{last}, {MAIN} UTC", yname="Depth (m)").waterfall_save(filename=f"example_waterfall_{stamp}")
    folk = Folk(pa).set_plot(title="Hole A f-k")
    folk.fk_save(filename=f"example_fk_{stamp}")
    logger.info("f-k peak: %s", folk.info[0])

    # one channel (bottom of hole A) as a plain trace
    Finger(load_mini([se.find(1378)], (MAIN, CUT), pad=PAD)).process(frequency=BAND).set_time_range(MAIN, d=CUT).focus_save(
        figsize=(18, 3), filename=f"example_wave_{stamp}"
    )


if __name__ == "__main__":
    start_log()
    main()
