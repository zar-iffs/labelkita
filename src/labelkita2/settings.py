"""LabelKita 2.0 settings (settings.json in the app's own folder). Never holds patient details.

Labels are always 9 x 6 cm: the FiSiCien size (8 x 6 cm) was never tested on a printer, so 2.0 doesn't
offer it (Zar, 2026-12-29). A "label_size" left in an older settings file is ignored."""
from __future__ import annotations

import json
from pathlib import Path

from labelkita.layout import TAG_STYLES

from .gui.palette import DEFAULT_SKIN, SKINS


class Settings:
    def __init__(self, path: Path):
        self.path = path
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self._d = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self._d = {}

    def _get(self, key: str, allowed, default):
        v = self._d.get(key, default)
        return v if v in allowed else default

    @property
    def skin(self) -> str:
        return self._get("skin", SKINS, DEFAULT_SKIN)

    @skin.setter
    def skin(self, v: str) -> None:
        self._d["skin"] = v

    @property
    def tag_style(self) -> str:
        return self._get("indication_tag", TAG_STYLES, "outline")

    @tag_style.setter
    def tag_style(self, v: str) -> None:
        self._d["indication_tag"] = v

    @property
    def printer(self) -> str:
        v = self._d.get("printer", "")
        return v if isinstance(v, str) else ""

    @printer.setter
    def printer(self, v: str) -> None:
        self._d["printer"] = v

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._d, indent=1), encoding="utf-8")
