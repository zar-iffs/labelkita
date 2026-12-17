"""Check for updates, LabelKita 2.0 line.

Both apps publish releases in the same GitHub repository. 2.0 releases (tags v2.*, asset
labelkita2-<version>-windows.zip) are never marked "latest", so the 0.1.x app, which only reads
releases/latest, never sees them. This app lists the releases and picks the newest v2.* one.
The phrase list (labelkita-data.zip) is shared: it comes from the newest 0.1.x release.
"""
from __future__ import annotations

import json
import re
from urllib.request import urlopen

from labelkita.updates import (NOTHING_CHANGED, UPDATE_REPO, UpdateError, UpdateInfo, _get, _ver,
                               latest_release)

RELEASES_LIST_URL = f"https://api.github.com/repos/{UPDATE_REPO}/releases?per_page=30"
RELEASES_PAGE = f"https://github.com/{UPDATE_REPO}/releases"
APP_ASSET = re.compile(r"^labelkita2-[0-9][^/]*-windows\.zip$")  # e.g. labelkita2-2.0.1-windows.zip
TAG = re.compile(r"^v2\.\d+")


def latest_v2(fetch=urlopen) -> UpdateInfo | None:
    """The newest published 2.x release, or None if there is none yet."""
    raw = _get(RELEASES_LIST_URL, fetch, "application/vnd.github+json", "check")
    try:
        rels = json.loads(raw)
        if not isinstance(rels, list):
            raise TypeError
    except (ValueError, TypeError) as e:
        raise UpdateError(f"The update server sent something unexpected. {NOTHING_CHANGED}") from e
    best = None
    for rel in rels:
        if not isinstance(rel, dict) or rel.get("draft") or rel.get("prerelease"):
            continue
        tag = str(rel.get("tag_name", ""))
        if TAG.match(tag) and (best is None or _ver(tag) > _ver(best["tag_name"])):
            best = rel
    if best is None:
        return None
    assets = {a.get("name"): a.get("browser_download_url") for a in best.get("assets", [])}
    app = next((u for n, u in assets.items() if n and APP_ASSET.match(n)), None)
    return UpdateInfo(best["tag_name"].lstrip("vV"), None, app, best.get("body") or "")


def check(current: str, fetch=urlopen) -> UpdateInfo | None:
    """A newer 2.x app, or None."""
    info = latest_v2(fetch)
    if info is None or _ver(info.version) <= _ver(current):
        return None
    return info


def latest_data_zip_url(fetch=urlopen) -> str | None:
    """The shared phrase list download (from the newest 0.1.x release)."""
    return latest_release(fetch).data_zip_url
