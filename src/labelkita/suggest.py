"""'Suggest translation' in Contribute: offline machine suggestions for new phrase-list wording.

The suggestions come from a separate translation helper (a small program plus a translation
model) that runs on this computer only. It is not part of the main download: the pharmacist
downloads it once, when they first ask for a suggestion, or installs it from a zip file.

Rules this module keeps:
- Only the Malay wording typed in Contribute is passed to the helper, never patient details,
  and it never leaves the computer (the helper has no network code).
- A suggestion only fills the boxes in Contribute. Nothing prints from it: labels print only from
  the phrase table, and a suggestion reaches the table only when the pharmacist has checked it and
  pressed Save word (then it is marked 'not yet verified' like any other local word).
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen

from .paths import user_dir
from .updates import UPDATE_REPO, UpdateError, _http_message, _network_message

# The helper is published once as its own GitHub release (not 'latest', so app updates are not
# affected). Bump PACK_VERSION when a new helper is published, and the app asks to download it again.
PACK_VERSION = 1
PACK_TAG = f"translator-{PACK_VERSION}"
PACK_ASSET = f"labelkita-translator-{PACK_VERSION}-windows.zip"
PACK_URL = f"https://github.com/{UPDATE_REPO}/releases/download/{PACK_TAG}/{PACK_ASSET}"
PACK_SIZE_MB = 600  # download size shown to the user (zip); kept in step with the release
MODEL_NAME = "NLLB-200 (distilled 600M), Meta AI"
EXE_NAME = "lk-translate.exe" if os.name == "nt" else "lk-translate"

# things that look like patient details: IC numbers, long digit runs, phone numbers
_PERSONAL = re.compile(r"\d{6}\s*-\s*\d{2}\s*-\s*\d{4}|\d{9,}|\+?6?01\d[\s-]?\d{3,4}[\s-]?\d{4}")


class SuggestError(Exception):
    pass


def helper_dir() -> Path:
    return user_dir() / "translator"


def _command() -> list[str] | None:
    """How to start the helper, or None if it isn't installed. LABELKITA_TRANSLATOR (a command
    line) overrides, for developers running from source."""
    env = os.environ.get("LABELKITA_TRANSLATOR")
    if env:
        return [env] if Path(env).exists() else shlex.split(env)
    d = helper_dir()
    exe = d / "lk-translate" / EXE_NAME
    if exe.exists() and (d / "model" / "labelkita-model.json").exists():
        return [str(exe), "--model", str(d / "model")]
    return None


def installed() -> bool:
    return _command() is not None


def looks_personal(text: str) -> bool:
    return bool(_PERSONAL.search(text or ""))


def install_from_zip(zip_path: Path) -> None:
    """Unpack a helper zip into helper_dir(), replacing any older helper, or change nothing."""
    try:
        z = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError) as e:
        raise SuggestError("This file is not a LabelKita translation helper zip, or it is damaged.") from e
    with z:
        names = z.namelist()
        for n in names:
            p = PurePosixPath(n)
            if p.is_absolute() or ".." in p.parts:
                raise SuggestError("The translation helper zip has unsafe file names. Nothing was changed.")
        root = ""
        if not any(n.startswith("model/labelkita-model.json") for n in names):
            # allow one top folder, e.g. labelkita-translator-1/
            tops = {n.split("/", 1)[0] for n in names}
            if len(tops) == 1:
                root = tops.pop() + "/"
        if f"{root}model/labelkita-model.json" not in names or not any(
                n.startswith(f"{root}lk-translate/lk-translate") for n in names):
            raise SuggestError("This zip is not a LabelKita translation helper. Nothing was changed.")
        dest = helper_dir()
        tmp = Path(tempfile.mkdtemp(prefix="translator-", dir=dest.parent))
        try:
            z.extractall(tmp)
            src = tmp / root if root else tmp
            old = dest.with_name("translator-old")
            shutil.rmtree(old, ignore_errors=True)
            if dest.exists():
                dest.rename(old)
            shutil.move(str(src), str(dest))
            shutil.rmtree(old, ignore_errors=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if os.name != "nt":
        exe = dest / "lk-translate" / EXE_NAME
        if exe.exists():
            exe.chmod(0o755)


def download_pack(progress=None, cancelled=lambda: False, fetch=urlopen) -> Path:
    """Download the helper zip to a temporary file and return its path. progress(done, total) in bytes."""
    req = Request(PACK_URL, headers={"Accept": "application/octet-stream", "User-Agent": "labelkita-updater"})
    fd, name = tempfile.mkstemp(suffix=".zip", prefix="labelkita-translator-")
    out = Path(name)
    try:
        with os.fdopen(fd, "wb") as f, fetch(req, timeout=30) as r:
            total = int(r.headers.get("Content-Length") or 0) if getattr(r, "headers", None) else 0
            done = 0
            while True:
                if cancelled():
                    raise SuggestError("Download cancelled. Nothing was changed.")
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except SuggestError:
        out.unlink(missing_ok=True)
        raise
    except Exception as e:  # noqa: BLE001 - one plain message for every network failure
        out.unlink(missing_ok=True)
        from urllib.error import HTTPError, URLError
        if isinstance(e, HTTPError):
            msg = _http_message(e, "download")
        elif isinstance(e, URLError):
            msg = _network_message(e.reason)
        else:
            msg = _network_message(e)
        raise SuggestError(msg.replace("update", "download")) from e
    return out


class Suggester:
    """Keeps one helper process running while Contribute is open (loading the model takes a few seconds)."""

    def __init__(self, command: list[str] | None = None):
        self._cmd = command or _command()
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self.model = ""

    def _start(self) -> None:
        if self._cmd is None:
            raise SuggestError("The translation helper is not installed.")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self._proc = subprocess.Popen(self._cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                          creationflags=flags)
        except OSError as e:
            raise SuggestError(f"The translation helper could not start ({e}).") from e
        first = self._read()
        if not first.get("ready"):
            self.close()
            raise SuggestError(first.get("error") or "The translation helper did not start properly.")
        self.model = first.get("model", "")

    def _read(self) -> dict:
        line = self._proc.stdout.readline() if self._proc and self._proc.stdout else ""
        if not line:
            raise SuggestError("The translation helper stopped unexpectedly.")
        try:
            return json.loads(line)
        except ValueError as e:
            raise SuggestError("The translation helper sent something unexpected.") from e

    def suggest(self, text: str, targets=("zh", "ta")) -> dict[str, str]:
        text = " ".join((text or "").split())
        if not text:
            return {}
        if looks_personal(text):
            raise SuggestError("This looks like it has patient details (an IC or phone number). "
                               "Only phrase-list wording can be translated.")
        with self._lock:
            if self._proc is None or self._proc.poll() is not None:
                self._start()
            try:
                self._proc.stdin.write(json.dumps({"text": text, "targets": list(targets)}) + "\n")
                self._proc.stdin.flush()
            except OSError as e:
                self.close()
                raise SuggestError("The translation helper stopped unexpectedly.") from e
            reply = self._read()
        if "error" in reply:
            raise SuggestError(reply["error"])
        return {k: str(v) for k, v in reply.items() if k in targets and v}

    def close(self) -> None:
        p, self._proc = self._proc, None
        if p is not None:
            try:
                p.stdin.close()
                p.wait(timeout=3)
            except Exception:  # noqa: BLE001
                p.kill()
