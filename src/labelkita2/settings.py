"""LabelKita 2.0 settings (settings.json in the app's own folder). Never holds patient details."""
from __future__ import annotations

import json
from pathlib import Path

from labelkita.gui.theme import DEFAULT_SKIN, SKINS
from labelkita.layout import TAG_STYLES, LabelSize

_SIZES = {"90x60": LabelSize.STANDARD_90x60, "80x60": LabelSize.FISICIEN_80x60}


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
    def label_size(self) -> LabelSize:
        return _SIZES[self._get("label_size", _SIZES, "90x60")]

    @label_size.setter
    def label_size(self, v: LabelSize) -> None:
        self._d["label_size"] = next(k for k, s in _SIZES.items() if s is v)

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
