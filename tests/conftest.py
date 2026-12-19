import os

# figures in tests are only saved, never shown: no window, no Tk (set before anything imports pyplot)
os.environ.setdefault("MPLBACKEND", "Agg")
