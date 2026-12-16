"""Optional USP pictogram set.

The USP Pictograms are licensed by The United States Pharmacopeial Convention to each user
free of charge, but the licence does not allow sublicensing, and the images may not be
modified. So LabelKita never ships them: each user fills in USP's form with their own email
and accepts the licence, USP emails them the download links, and they import the GIF zip here. The images are copied unchanged
(caption and copyright mark included) into this computer's LabelKita folder only.

USP pictograms are never mixed with LabelKita's own: in USP mode a how-to-take item that
USP has no pictogram for gets words only.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

from .paths import user_dir

LICENCE_URL = "https://www.usp.org/health-quality-safety/usp-pictograms"
PREFIX = "usp:"

# LabelKita pictogram name -> USP pictogram number. Only close matches: a name missing here
# has no USP pictogram (USP before/after food exist only as "1 hour"/"2 hours" versions,
# which do not match the plain MyPhIS wording).
USP_MAP: dict[str, str] = {
    "with_food": "18",          # Take with meals
    "morning": "67",            # Take in the morning
    "night": "22",              # Take at bedtime
    "do_not_chew": "48",        # Do not chew
    "do_not_crush": "33",       # Do not break or crush tablets or open capsules
    "under_tongue": "46",       # Dissolve under the tongue
    "dissolve_in_water": "45",  # Dissolve in water
    "with_water": "38",         # Take with a glass of water
    "shake_well": "39",         # Shake well
    "wash_hands": "41",         # Wash hands
    "eye_drops": "29",          # Place drops in lower eyelid
    "ear_drops": "31",          # Place drops in ear
    "nose_spray": "77",         # Nasal spray
    "inhaler": "71",            # Inhaler
    "insert_rectal": "27",      # Insert into rectum
    "inject_under_skin": "61",  # Injection
    "refrigerate": "20",        # Store in refrigerator
}

# USP's "Take n times a day" pictograms (morning, noon, evening, bedtime panels), and the
# "with meals" versions. Used in place of LabelKita's dose grid, which is never drawn on a
# USP label (no mixing), and only where that grid would show (tablets and capsules with a
# whole "n kali sehari" and the usual times). USP has no "once a day" pictogram.
SCHEDULE: dict[int, str] = {2: "04", 3: "16", 4: "15"}             # Take 2 / 3 / 4 times a day
SCHEDULE_WITH_MEALS: dict[int, str] = {2: "03", 3: "14", 4: "13"}  # ... with meals (4: and at bedtime)

_NAME = re.compile(r"^(\d{2}A?)\.GIF$", re.IGNORECASE)
MAX_FILE_BYTES = 2_000_000
MAX_ENTRIES = 1_000


class ImportFailed(Exception):
    """The chosen file is not a USP pictogram GIF zip. The message says why."""


def usp_dir() -> Path:
    return user_dir() / "usp_pictograms"


def image_path(number: str) -> Path | None:
    f = usp_dir() / f"{number.upper()}.GIF"
    return f if f.exists() else None


def installed() -> bool:
    return any(image_path(n) for n in USP_MAP.values())


def usp_name(name: str) -> str | None:
    """The pictogram name to draw for one of ours in USP mode, or None when USP has none (or it is not imported)."""
    n = USP_MAP.get(name)
    return f"{PREFIX}{n}" if n and image_path(n) else None


def schedule_name(times_per_day: int, with_meals: bool) -> str | None:
    """The USP "Take n times a day" pictogram (the "with meals" one if asked and imported), or None."""
    for table in ((SCHEDULE_WITH_MEALS,) if with_meals else ()) + (SCHEDULE,):
        n = table.get(times_per_day)
        if n and image_path(n):
            return f"{PREFIX}{n}"
    return None


def import_zip(path: Path) -> int:
    """Copy the USP GIFs from the zip, byte for byte, into this computer's LabelKita folder.
    Only files named like 18.GIF or 05A.GIF are taken; nothing else in the zip is read.
    Returns how many were copied."""
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as e:
        raise ImportFailed("This file is not a zip file.") from e
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ENTRIES:
            raise ImportFailed("This zip has too many files to be the USP pictogram set.")
        picked: dict[str, zipfile.ZipInfo] = {}
        for info in infos:
            if info.is_dir():
                continue
            m = _NAME.match(info.filename.replace("\\", "/").rsplit("/", 1)[-1])
            if m and info.file_size <= MAX_FILE_BYTES:
                picked[m.group(1).upper()] = info
        if not any(n in picked for n in USP_MAP.values()):
            raise ImportFailed("No USP pictogram GIFs (such as 18.GIF) were found in this zip. "
                               "Use the GIF zip from USP's email, not the EPS one.")
        out = usp_dir()
        out.mkdir(parents=True, exist_ok=True)
        for number, info in picked.items():
            data = zf.read(info)
            if not data.startswith((b"GIF87a", b"GIF89a")):
                continue
            (out / f"{number}.GIF").write_bytes(data)
    return sum(1 for n in picked if image_path(n))


def remove() -> None:
    d = usp_dir()
    if d.exists():
        for f in d.glob("*.GIF"):
            f.unlink()
