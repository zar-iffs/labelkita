"""'Check for updates': fetch the latest GitHub release and install new phrase data.

Only a plain GET of the public releases URL is made. Nothing about the user,
the PC or any patient is sent.
"""
from __future__ import annotations

import csv
import io
import json
import shutil
import socket
import ssl
import tempfile
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .phrases import template_problem

# Set this to the repository that publishes releases. The releases must be readable
# without signing in (a public repo, or a public repo just for releases).
UPDATE_REPO = "zar-iffs/labelkita"
RELEASES_URL = f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest"
LATEST_PAGE_URL = f"https://github.com/{UPDATE_REPO}/releases/latest"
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
    """'v0.1.10' -> (0, 1, 10). Anything after the numbers ('-beta', '+build') is ignored."""
    parts = []
    for x in v.strip().lstrip("vV").split("."):
        m = re.match(r"\d+", x)
        if not m:
            break
        parts.append(int(m.group()))
    return tuple(parts) or (0,)


NOTHING_CHANGED = "Nothing was changed."


def _http_message(e: HTTPError, what: str) -> str:
    code = e.code
    headers = e.headers or {}
    if code == 404:
        if what == "check":
            return (f"LabelKita can't see the update page on GitHub ({UPDATE_REPO}). The repository may be "
                    f"private, or no release has been published yet. {NOTHING_CHANGED}")
        return f"The update file is missing from the release on GitHub. {NOTHING_CHANGED}"
    if code in (403, 429) and (headers.get("X-RateLimit-Remaining") == "0" or code == 429):
        when = ""
        try:
            when = " after " + datetime.fromtimestamp(int(headers.get("X-RateLimit-Reset"))).strftime("%H:%M")
        except (TypeError, ValueError, OverflowError, OSError):
            pass
        return (f"GitHub has had too many update checks from this network for now. Try again{when}. "
                f"{NOTHING_CHANGED}")
    if code == 407:
        return ("The network's proxy server needs a sign-in that LabelKita can't do. Ask IT to allow "
                f"github.com and api.github.com, or update from another network. {NOTHING_CHANGED}")
    if code == 403:
        return ("The network blocked the update server (HTTP 403). Ask IT to allow github.com, "
                f"api.github.com and objects.githubusercontent.com. {NOTHING_CHANGED}")
    if code >= 500:
        return f"GitHub is having problems right now (HTTP {code}). Try again later. {NOTHING_CHANGED}"
    return f"The update server answered with an error (HTTP {code}). {NOTHING_CHANGED}"


def _network_message(reason) -> str:
    if isinstance(reason, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(reason):
        return ("The secure connection to GitHub couldn't be checked (certificate problem). Check that this "
                "computer's date and time are right. On a hospital network, IT may need to allow github.com. "
                f"{NOTHING_CHANGED}")
    if isinstance(reason, ssl.SSLError):
        return (f"The secure connection to GitHub failed ({reason}). The network may be blocking it. "
                f"{NOTHING_CHANGED}")
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return ("The update server took too long to answer. The connection may be slow or blocked. "
                f"Try again later. {NOTHING_CHANGED}")
    if isinstance(reason, socket.gaierror):
        return ("No internet connection, or this network can't find github.com. "
                f"{NOTHING_CHANGED}")
    return (f"No internet connection, or the update server can't be reached ({reason}). "
            f"{NOTHING_CHANGED}")


def _open(url: str, fetch, accept: str):
    req = Request(url, headers={"Accept": accept, "User-Agent": "labelkita-updater"})
    return fetch(req, timeout=20)


def _get(url: str, fetch, accept: str, what: str = "download") -> bytes:
    try:
        with _open(url, fetch, accept) as r:
            return r.read()
    except HTTPError as e:  # before URLError: HTTPError is a URLError
        raise UpdateError(_http_message(e, what)) from e
    except URLError as e:
        raise UpdateError(_network_message(e.reason)) from e
    except (TimeoutError, ssl.SSLError) as e:
        raise UpdateError(_network_message(e)) from e
    except OSError as e:
        raise UpdateError(f"Couldn't download the update ({e}). {NOTHING_CHANGED}") from e


def _latest_from_web(fetch) -> UpdateInfo:
    """Fallback when GitHub's API refuses (it allows 60 checks an hour per network): the public
    releases page redirects /releases/latest to /releases/tag/<tag>, and asset links follow a fixed pattern."""
    try:
        with _open(LATEST_PAGE_URL, fetch, "text/html") as r:
            final = r.geturl()
    except HTTPError as e:
        raise UpdateError(_http_message(e, "check")) from e
    except URLError as e:
        raise UpdateError(_network_message(e.reason)) from e
    except (TimeoutError, ssl.SSLError) as e:
        raise UpdateError(_network_message(e)) from e
    m = re.search(r"/releases/tag/([^/?#]+)$", final or "")
    if not m:
        raise UpdateError(f"The update server sent something unexpected. {NOTHING_CHANGED}")
    tag = m.group(1)
    ver = tag.lstrip("vV")
    base = f"https://github.com/{UPDATE_REPO}/releases/download/{tag}"
    return UpdateInfo(ver, f"{base}/{DATA_ASSET}", f"{base}/labelkita-{ver}-windows.zip", "")


def latest_release(fetch=urlopen) -> UpdateInfo:
    try:
        with _open(RELEASES_URL, fetch, "application/vnd.github+json") as r:
            raw = r.read()
    except HTTPError as e:
        if e.code in (403, 429) or e.code >= 500:
            return _latest_from_web(fetch)
        raise UpdateError(_http_message(e, "check")) from e
    except URLError as e:
        raise UpdateError(_network_message(e.reason)) from e
    except (TimeoutError, ssl.SSLError) as e:
        raise UpdateError(_network_message(e)) from e
    try:
        rel = json.loads(raw)
        tag = rel["tag_name"]
    except (ValueError, KeyError, TypeError) as e:
        raise UpdateError(f"The update server sent something unexpected. {NOTHING_CHANGED}") from e
    assets = {a.get("name"): a.get("browser_download_url") for a in rel.get("assets", [])}
    app = next((u for n, u in assets.items() if n and APP_ASSET.match(n)), None)
    return UpdateInfo(tag.lstrip("vV"), assets.get(DATA_ASSET), app, rel.get("body") or "")


def check_for_update(current: str, fetch=urlopen) -> UpdateInfo | None:
    info = latest_release(fetch)
    if _ver(info.version) <= _ver(current):
        return None
    return info


def download(url: str, fetch=urlopen) -> bytes:
    return _get(url, fetch, "application/octet-stream", "download")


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
