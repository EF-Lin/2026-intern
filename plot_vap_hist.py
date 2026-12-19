import pandas as pd

from midas.plot import plot_hist
from midas.utils import load_config, start_log

if __name__ == "__main__":
    start_log()
    cfg = load_config()["hist"]
    plot_hist(pd.read_csv(cfg["csv"]), "v_ap", highlight_time=cfg["highlight_time"], **cfg["v_ap"])
