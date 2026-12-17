"""The phrase table: Malay MyPhIS wording -> translations, plain wording and pictograms.

Two CSV files: the shipped master table (updated from GitHub releases) and a
local table of entries pharmacists added at the counter. A verified master entry
always wins; otherwise a local entry overrides the master one.
"""
from __future__ import annotations

import csv
import re
from dataclasses import asdict
from pathlib import Path

from .model import PhraseEntry

MASTER_PATH = Path(__file__).parent / "data" / "phrases.csv"
COLUMNS = ["kind", "key", "zh", "ta", "sem", "plain_ms", "pictograms", "added_by", "verified_by"]


TEMPLATE_FIELDS = {"dose_line": {"dose", "unit", "tpd"}, "dose_line_no_freq": {"dose", "unit"},
                   "indication": {"x"}}


def template_problem(key: str, text: str) -> str | None:
    """None if this template text is safe to use, else a plain explanation.

    A template must contain each of its placeholders exactly once and no other braces, so a
    translation can never drop the dose or the frequency."""
    need = TEMPLATE_FIELDS.get(key)
    if need is None or not text:
        return None
    found = re.findall(r"\{([^{}]*)\}", text)
    leftover = re.sub(r"\{[^{}]*\}", "", text)
    if "{" in leftover or "}" in leftover:
        return "has an unmatched { or }"
    missing = [f"{{{n}}}" for n in sorted(need) if found.count(n) != 1]
    extra = [f"{{{n}}}" for n in found if n not in need]
    if missing:
        return "must contain " + ", ".join(missing) + " exactly once"
    if extra:
        return "contains unknown placeholder " + ", ".join(extra)
    return None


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
            texts = {c: (row.get(c) or "").strip() for c in ("zh", "ta", "sem", "plain_ms")}
            if kind == "template":
                texts = {c: ("" if template_problem(key, v) else v) for c, v in texts.items()}
            out[(kind, norm(key))] = PhraseEntry(
                key=key, kind=kind,
                zh=texts["zh"], ta=texts["ta"], sem=texts["sem"], plain_ms=texts["plain_ms"],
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


def _content(e: PhraseEntry) -> tuple:
    return (e.zh, e.ta, e.sem, e.plain_ms, tuple(e.pictograms))


TEXT_COLUMNS = ("zh", "ta", "sem", "plain_ms", "pictograms")


def merge_contributions(master_rows: list[dict], contrib_rows: list[dict]) -> tuple[list[dict], dict]:
    """Merge rows exported from Contribute into the main phrase list's rows.

    Returns (new master rows, report). Every merged row is marked not yet verified
    (verified_by empty). A verified main-list row is never changed: a different contribution
    for it is only reported, for the keeper to review by hand. Existing rows keep their order;
    new words go at the end."""
    rows = [{c: (r.get(c) or "") for c in COLUMNS} for r in master_rows]
    index = {(r["kind"].strip(), norm(r["key"])): i for i, r in enumerate(rows)}
    report = {"added": [], "updated": [], "same": [], "verified_conflict": [], "rejected": []}
    for raw in contrib_rows:
        kind, key = (raw.get("kind") or "").strip(), " ".join((raw.get("key") or "").split())
        if not kind or not key:
            continue
        new = {c: (raw.get(c) or "").strip() for c in TEXT_COLUMNS}
        new["pictograms"] = ";".join(p.strip() for p in new["pictograms"].split(";") if p.strip())
        label = f"{kind}: {key}"
        if kind == "template":
            bad = [f"{c} {template_problem(key, new[c])}" for c in TEXT_COLUMNS[:4]
                   if template_problem(key, new[c])]
            if bad:
                report["rejected"].append(f"{label} ({'; '.join(bad)})")
                continue
        added_by = (raw.get("added_by") or "").strip()
        i = index.get((kind, norm(key)))
        if i is None:
            rows.append({"kind": kind, "key": key, **new, "added_by": added_by, "verified_by": ""})
            index[(kind, norm(key))] = len(rows) - 1
            report["added"].append(label)
            continue
        old = rows[i]
        merged = {c: new[c] or old[c].strip() for c in TEXT_COLUMNS}
        if all(merged[c] == old[c].strip() for c in TEXT_COLUMNS):
            report["same"].append(label)
        elif old["verified_by"].strip():
            changed = ", ".join(c for c in TEXT_COLUMNS if merged[c] != old[c].strip())
            report["verified_conflict"].append(f"{label} (differs in {changed})")
        else:
            old.update(merged)
            old["added_by"] = added_by or old["added_by"]
            old["verified_by"] = ""
            report["updated"].append(label)
    return rows, report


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

    def contributions(self) -> list[PhraseEntry]:
        """Local entries worth sending back: new words, or words whose wording or pictograms
        differ from the main list (an update may already carry a word this computer saved)."""
        out = []
        for k, e in self._local.items():
            m = self._master.get(k)
            if m is None or _content(m) != _content(e):
                out.append(e)
        return out

    def export_local(self, dest: Path) -> int:
        """Write only the new or changed local entries; return how many."""
        entries = self.contributions()
        _write(Path(dest), entries)
        return len(entries)

    def local_entries(self) -> list[PhraseEntry]:
        return list(self._local.values())
