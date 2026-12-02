"""Where the app keeps its own (non-patient) files: settings, local phrases, downloaded updates."""
from __future__ import annotations

import os
from pathlib import Path


def user_dir() -> Path:
    if os.environ.get("LABELKITA_HOME"):
        d = Path(os.environ["LABELKITA_HOME"])
    elif os.name == "nt" and os.environ.get("APPDATA"):
        d = Path(os.environ["APPDATA"]) / "LabelKita"
    else:
        d = Path.home() / ".labelkita"
    d.mkdir(parents=True, exist_ok=True)
    return d
