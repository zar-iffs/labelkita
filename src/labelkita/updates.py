"""'Check for updates': fetch the latest GitHub release and install new phrase data.

Only a plain GET of the public releases URL is made. Nothing about the user,
the PC or any patient is sent.
"""
from __future__ import annotations

import csv
import io
import json
import shutil
import tempfile
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.error import URLError
from urllib.request import Request, urlopen

from .phrases import template_problem

# Set this to the repository that publishes releases. The releases must be readable
# without signing in (a public repo, or a public repo just for releases).
UPDATE_REPO = "zar-iffs/labelkita"
RELEASES_URL = f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest"
DATA_ASSET = "labelkita-data.zip"
APP_ASSET = re.compile(r"^labelkita-[0-9][^/]*-windows\.zip$")  # e.g. labelkita-0.2.0-windows.zip
REQUIRED_COLUMNS = {"kind", "key", "zh", "ta", "sem", "plain_ms", "pictograms", "added_by", "verified_by"}


class UpdateError(Exception):
    pass


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    data_zip_url: str | None
    app_zip_url: str | None
    notes: str


def _ver(v: str) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in v.lstrip("vV").split("."))
    except ValueError:
        return (0,)


def _get(url: str, fetch, accept: str) -> bytes:
    req = Request(url, headers={"Accept": accept, "User-Agent": "labelkita-updater"})
    try:
        with fetch(req, timeout=20) as r:
            return r.read()
    except URLError as e:
        raise UpdateError("No internet connection, or the update server can't be reached. Nothing was changed.") from e
    except OSError as e:
        raise UpdateError(f"Couldn't download the update ({e}). Nothing was changed.") from e


def check_for_update(current: str, fetch=urlopen) -> UpdateInfo | None:
    raw = _get(RELEASES_URL, fetch, "application/vnd.github+json")
    try:
        rel = json.loads(raw)
        tag = rel["tag_name"]
    except (ValueError, KeyError) as e:
        raise UpdateError("The update server sent something unexpected. Nothing was changed.") from e
    if _ver(tag) <= _ver(current):
        return None
    assets = {a.get("name"): a.get("browser_download_url") for a in rel.get("assets", [])}
    app = next((u for n, u in assets.items() if n and APP_ASSET.match(n)), None)
    return UpdateInfo(tag.lstrip("vV"), assets.get(DATA_ASSET), app, rel.get("body") or "")


def download(url: str, fetch=urlopen) -> bytes:
    return _get(url, fetch, "application/octet-stream")


def apply_data_update(zip_bytes: bytes, data_dir: Path) -> None:
    """Replace phrases.csv and pictograms/ in data_dir all at once, or change nothing."""
    data_dir = Path(data_dir)
    try:
        z = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as e:
        raise UpdateError("The downloaded update is damaged. Nothing was changed.") from e
    with z:
        names = z.namelist()
        for n in names:
            p = PurePosixPath(n)
            if p.is_absolute() or ".." in p.parts:
                raise UpdateError("The downloaded update has unsafe file names. Nothing was changed.")
        if "phrases.csv" not in names:
            raise UpdateError("The downloaded update has no phrase list. Nothing was changed.")
        text = z.read("phrases.csv").decode("utf-8-sig", errors="strict")
        header = next(csv.reader(io.StringIO(text)), [])
        if not REQUIRED_COLUMNS <= set(header):
            raise UpdateError("The downloaded phrase list is not in the expected format. Nothing was changed.")
        for row in csv.DictReader(io.StringIO(text)):
            if (row.get("kind") or "").strip() == "template":
                for col in ("zh", "ta", "sem", "plain_ms"):
                    problem = template_problem((row.get("key") or "").strip(), (row.get(col) or "").strip())
                    if problem:
                        raise UpdateError(f"The downloaded phrase list has a broken sentence pattern "
                                          f"('{row.get('key')}' in {col} {problem}). Nothing was changed.")
        data_dir.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".update-", dir=data_dir.parent))
        try:
            (staging / "pictograms").mkdir()
            (staging / "phrases.csv").write_text(text, encoding="utf-8")
            for n in names:
                p = PurePosixPath(n)
                if len(p.parts) == 2 and p.parts[0] == "pictograms" and p.suffix == ".svg":
                    (staging / "pictograms" / p.name).write_bytes(z.read(n))
            old = data_dir.with_name(data_dir.name + ".old")
            if old.exists():
                shutil.rmtree(old)
            if data_dir.exists():
                data_dir.rename(old)
            staging.rename(data_dir)
            if old.exists():
                shutil.rmtree(old)
        finally:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
