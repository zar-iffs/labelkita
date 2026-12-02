"""The phrase table: Malay PhIS wording -> translations, plain wording and pictograms.

Two CSV files: the shipped master table (updated from GitHub releases) and a
local table of entries pharmacists added at the counter. A verified master entry
always wins; otherwise a local entry overrides the master one.
"""
from __future__ import annotations

import csv
from dataclasses import asdict
from pathlib import Path

from .model import PhraseEntry

MASTER_PATH = Path(__file__).parent / "data" / "phrases.csv"
COLUMNS = ["kind", "key", "zh", "ta", "sem", "plain_ms", "pictograms", "added_by", "verified_by"]


def norm(key: str) -> str:
    return " ".join(key.split()).casefold()


def _read(path: Path, source: str) -> dict[tuple[str, str], PhraseEntry]:
    out: dict[tuple[str, str], PhraseEntry] = {}
    if path is None or not Path(path).exists():
        return out
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            kind, key = (row.get("kind") or "").strip(), " ".join((row.get("key") or "").split())
            if not kind or not key:
                continue
            out[(kind, norm(key))] = PhraseEntry(
                key=key, kind=kind,
                zh=(row.get("zh") or "").strip(), ta=(row.get("ta") or "").strip(),
                sem=(row.get("sem") or "").strip(), plain_ms=(row.get("plain_ms") or "").strip(),
                pictograms=[p.strip() for p in (row.get("pictograms") or "").split(";") if p.strip()],
                added_by=(row.get("added_by") or "").strip(),
                verified_by=(row.get("verified_by") or "").strip(),
                source=source)
    return out


def _write(path: Path, entries) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for e in entries:
            d = asdict(e)
            d["pictograms"] = ";".join(e.pictograms)
            w.writerow({c: d[c] for c in COLUMNS})
    tmp.replace(path)


class PhraseTable:
    def __init__(self, master: dict, local: dict, local_path: Path | None):
        self._master, self._local, self._local_path = master, local, local_path

    @classmethod
    def load(cls, master: Path, local: Path | None) -> "PhraseTable":
        return cls(_read(master, "master"), _read(local, "local") if local else {}, local)

    def lookup(self, kind: str, key: str) -> PhraseEntry | None:
        k = (kind, norm(key))
        m, l = self._master.get(k), self._local.get(k)
        if m is not None and m.verified:
            return m
        return l or m

    def resolve(self, kind: str, key: str, lang) -> PhraseEntry | None:
        """Best entry for one language: a verified master entry that has this language, else a
        local entry that has it, else any entry with it, else whatever exists (for pictograms)."""
        k = (kind, norm(key))
        m, l = self._master.get(k), self._local.get(k)
        has = lambda e: e is not None and bool(e.text_for(lang))  # noqa: E731
        for e in ((m if m is not None and m.verified else None), l, m):
            if has(e):
                return e
        return self.lookup(kind, key)

    def add_local(self, entry: PhraseEntry) -> None:
        if self._local_path is None:
            raise RuntimeError("no local phrase file configured")
        e = PhraseEntry(**{**asdict(entry), "key": " ".join(entry.key.split()), "source": "local"})
        self._local[(e.kind, norm(e.key))] = e
        _write(self._local_path, self._local.values())

    def export_local(self, dest: Path) -> int:
        _write(Path(dest), self._local.values())
        return len(self._local)

    def local_entries(self) -> list[PhraseEntry]:
        return list(self._local.values())
