"""Stand-in USP pictograms for tests: plain grey GIFs, never USP's own images (licence)."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

from labelkita import usp
from labelkita2 import indications


def all_numbers() -> set[str]:
    return (set(usp.USP_MAP.values()) | set(usp.USP_ONLY.values())
            | set(usp.SCHEDULE.values()) | set(usp.SCHEDULE_WITH_MEALS.values())
            | set(indications.NUMBERS))


def stand_in_gif() -> bytes:
    buf = io.BytesIO()
    Image.new("L", (170, 210), 128).save(buf, "GIF")
    return buf.getvalue()


def install_stand_ins() -> Path:
    d = usp.usp_dir()
    d.mkdir(parents=True, exist_ok=True)
    data = stand_in_gif()
    for n in all_numbers():
        (d / f"{n}.GIF").write_bytes(data)
    return d
