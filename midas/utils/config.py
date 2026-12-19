import tomllib
from pathlib import Path
from typing import Any

DEFAULT_CONFIG = Path("config.toml")  # in the working directory, like the outputs (image/, web/data/ …)


def load_config(path: str | Path = DEFAULT_CONFIG) -> dict[str, Any]:
    with open(path, "rb") as f:
        return tomllib.load(f)
