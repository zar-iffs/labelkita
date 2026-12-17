"""LabelKita 2.0 keeps its own settings and USP pictures, apart from the 0.1.x app's."""
from __future__ import annotations

import os
from pathlib import Path


def home() -> Path:
    if os.environ.get("LABELKITA_HOME"):
        return Path(os.environ["LABELKITA_HOME"])
    if os.name == "nt" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "LabelKita2"
    return Path.home() / ".labelkita2"


def use_home() -> Path:
    """Point the shared code (labelkita.paths.user_dir) at this app's folder. Call before anything else."""
    d = home()
    os.environ["LABELKITA_HOME"] = str(d)
    d.mkdir(parents=True, exist_ok=True)
    return d
