"""Turn MyPhIS labels into the content of the new labels for a language and layout.

Never guesses: any slot without an entry (or with an empty translation) for the
chosen language is collected, and UnknownPhrases lists all of them at once.
Numbers (dose, times per day, quantity, dates) are copied from MyPhIS verbatim.

A translation of "-" means "print no words for this in the selected language": the
pictograms (and their captions) carry it instead, and the small Malay original line
still shows the MyPhIS wording so staff can check. Pictograms may carry a caption, written
"name[caption key]" in the table, e.g. "before_food[30 min]"; the caption is looked up
as kind "caption" in the selected language.

Left off every new label to make room: the reference number (MRN), the department,
the supply period, the price and the print time. The warning line stays in Malay only.
"""
from __future__ import annotations

import re

from .dose_grid import ROLE as GRID_ROLE, TIMES, dose_grid
from .instruction import parse_instruction
from .model import Language, LabelContent, Layout, PhisLabel, PhraseEntry, UnknownPhrases
from .phrases import PhraseTable

OMIT = "-"
_PICTO = re.compile(r"^(?P<name>[^\[\]]+?)\s*(?:\[(?P<caption>[^\[\]]*)\])?$")
_SEP = {Language.CHINESE: "，"}
_COLON = {Language.CHINESE: "："}
# Malay wording used when the table has no plain_ms template (Malay is the source, so this is not a guess).
_MALAY_TEMPLATES = {"dose_line": "{dose} {unit}, {tpd} kali sehari", "dose_line_no_freq": "{dose} {unit}"}


class _Collector:
    def __init__(self, table: PhraseTable, lang: Language, required: bool):
        self.table, self.lang, self.required = table, lang, required
        self.missing: list[tuple[str, str, object]] = []
        self.used: list[PhraseEntry] = []

    def get(self, kind: str, key: str, fallback: str | None = None) -> str:
        e = self.table.resolve(kind, key, self.lang)
        text = e.text_for(self.lang) if e else ""
        if e and text.strip() == OMIT:
            self.used.append(e)  # no words in this language; its pictograms say it
            return ""
        if e and text:
            self.used.append(e)
            return text
        if e:
            self.used.append(e)  # still use its pictograms
        if self.required:
            item = (kind, key, self.lang)
            if item not in self.missing:
                self.missing.append(item)
            return ""
        return fallback if fallback is not None else key

    def pictograms(self) -> tuple[list[str], dict[str, str]]:
        """Pictogram names in order of use, and the caption to print under each one that has one."""
        out: list[str] = []
        captions: dict[str, str] = {}
        for e in list(self.used):
            for token in e.pictograms:
                m = _PICTO.match(token.strip())
                if not m:
                    continue
                name, cap = m["name"].strip(), (m["caption"] or "").strip()
                if name not in out:
                    out.append(name)
                if cap and name not in captions:
                    text = self.get("caption", cap, cap)
                    if text:
                        captions[name] = text
        return out, captions


def sentences(text: str) -> list[str]:
    """Split MyPhIS notes into sentences to look up one by one ("Simpan dalam petisejuk (2-8 C). Jangan ...")."""
    out = []
    for part in re.split(r"(?<=\.)\s+", " ".join(text.split())):
        part = part.rstrip(". ").strip()
        if part:
            out.append(part)
    return out


def _instruction(label: PhisLabel, c: _Collector) -> tuple[str, list[str]]:
    """Returns (dose line, other instructions). The dose line carries the numbers."""
    s = parse_instruction([label.dose_line])
    sep = _SEP.get(c.lang, ", ")
    dose = ""
    if s.dose:
        verb = c.get("verb", s.verb)
        unit = c.get("unit", s.unit)
        if s.times_per_day:
            tpl = c.get("template", "dose_line", _MALAY_TEMPLATES["dose_line"])
            body = tpl.format(dose=s.dose, unit=unit, tpd=s.times_per_day) if tpl else ""
        else:
            tpl = c.get("template", "dose_line_no_freq", _MALAY_TEMPLATES["dose_line_no_freq"])
            body = tpl.format(dose=s.dose, unit=unit) if tpl else ""
        dose = f"{verb}{_COLON.get(c.lang, ': ')}{body}" if verb and body else ""
    extra = [c.get("phrase", p) for p in s.phrases]
    if label.route:
        extra.append(c.get("route", label.route))
    if label.how_to_use:
        extra.append(c.get("phrase", label.how_to_use))
    extra = [e for e in extra if e]
    if not s.dose:  # no recognised dose: the whole wording goes in the prominent line
        return sep.join(extra), []
    return dose, extra


def _original(label: PhisLabel) -> str:
    """The Malay wording as MyPhIS printed it, in small type so the pharmacist can check the translation."""
    return " · ".join(x for x in (label.dose_line, label.route, label.how_to_use, label.notes) if x)


def _one(label: PhisLabel, lang: Language, layout: Layout, table: PhraseTable,
         missing: list) -> list[LabelContent]:
    malay = lang is Language.MALAY
    c = _Collector(table, lang, required=not malay)
    sep = _SEP.get(lang, ", ")

    if malay:  # Malay is the source: print it as MyPhIS wrote it, but still pick up pictograms
        _instruction(label, c)
        for n in sentences(label.notes):
            c.get("phrase", n)
        dose = label.dose_line
        instruction = " · ".join(x for x in (label.route, label.how_to_use) if x)
        notes = label.notes
        indication = label.indication
        warning = label.warning
    else:
        dose, extra = _instruction(label, c)
        instruction = sep.join(extra)
        notes = sep.join(x for x in (c.get("phrase", n) for n in sentences(label.notes)) if x)
        indication = ""
        if label.indication:
            ind = c.get("indication", label.indication)
            tpl = c.get("template", "indication")
            indication = tpl.format(x=ind) if tpl and ind else ""
        warning = label.warning  # Malay only, as MyPhIS printed it
    patient = ("patient", label.patient_name)
    ids = ("ic_rn", label.ic_number)  # no reference number (MRN) or department
    facility = ("facility", label.facility)
    drug = ("drug", label.drug)
    pics, captions = c.pictograms()
    slots = parse_instruction([label.dose_line])
    grid = dose_grid(slots.dose, slots.unit, slots.times_per_day, pics)
    if grid:  # the grid shows the times, so the separate time-of-day pictograms go
        pics = [p for p in pics if p not in TIMES]
    how = ([("dose", dose)] + ([(GRID_ROLE, grid)] if grid else [])
           + ([("instruction", instruction)] if instruction else [])
           + ([("notes", notes)] if notes else []))
    originals = [] if malay else [("instruction_ms", _original(label))]
    printed_date = label.printed_at.split(" ")[0] if label.printed_at else ""  # date only, no time
    supply = ("quantity_date", "   ".join(x for x in (label.quantity, printed_date) if x))
    ind = [("indication", indication)] if indication else []
    warn = ("warning", warning)
    unverified = any(not e.verified for e in c.used)

    if layout is Layout.LOW_VISION:
        # label 1: what it is (and the Malay original for checking); label 2: only how to take it
        first = [facility, patient, ids, drug, *ind, *originals, supply, warn]
        second = [patient, drug, *how]
        out = [LabelContent(first, [], unverified, lang, layout),
               LabelContent(second, pics, unverified, lang, layout, captions)]
    else:
        lines = [facility, patient, ids, drug, *how, *originals, *ind, supply, warn]
        out = [LabelContent(lines, pics, unverified, lang, layout, captions)]
    missing.extend(m for m in c.missing if m not in missing)
    return out


def build_labels(labels: list[PhisLabel], lang: Language, layout: Layout,
                 table: PhraseTable) -> list[LabelContent]:
    missing: list = []
    out: list[LabelContent] = []
    for label in labels:
        out.extend(_one(label, lang, layout, table, missing))
    if missing:
        raise UnknownPhrases(missing)
    return out
