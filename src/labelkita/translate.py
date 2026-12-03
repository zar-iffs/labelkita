"""Turn PhIS labels into the content of the new labels for a language and layout.

Never guesses: any slot without an entry (or with an empty translation) for the
chosen language is collected, and UnknownPhrases lists all of them at once.
Numbers (dose, times per day, quantity, dates, price) are copied from PhIS verbatim.
"""
from __future__ import annotations

import re

from .instruction import parse_instruction
from .model import Language, LabelContent, Layout, PhisLabel, PhraseEntry, UnknownPhrases
from .phrases import PhraseTable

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

    def pictograms(self) -> list[str]:
        out: list[str] = []
        for e in self.used:
            for p in e.pictograms:
                if p not in out:
                    out.append(p)
        return out


def sentences(text: str) -> list[str]:
    """Split PhIS notes into sentences to look up one by one ("Simpan dalam petisejuk (2-8 C). Jangan ...")."""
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
    """The Malay wording as PhIS printed it, in small type so the pharmacist can check the translation."""
    return " · ".join(x for x in (label.dose_line, label.route, label.how_to_use, label.notes) if x)


def _one(label: PhisLabel, lang: Language, layout: Layout, table: PhraseTable,
         missing: list) -> list[LabelContent]:
    malay = lang is Language.MALAY
    c = _Collector(table, lang, required=not malay)
    sep = _SEP.get(lang, ", ")

    if malay:  # Malay is the source: print it as PhIS wrote it, but still pick up pictograms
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
        w = c.get("warning", label.warning)
        warning = f"{w} · {label.warning}"
    missing.extend(m for m in c.missing if m not in missing)

    patient = ("patient", label.patient_name)
    ids = ("ic_rn", "   ".join(x for x in (f"{label.ref_no} {label.clinic}".strip(), label.ic_number) if x))
    facility = ("facility", label.facility)
    drug = ("drug", label.drug)
    how = ([("dose", dose)] + ([("instruction", instruction)] if instruction else [])
           + ([("notes", notes)] if notes else []))
    originals = [] if malay else [("instruction_ms", _original(label))]
    supply = ("quantity_date", "   ".join(x for x in (label.period, label.quantity, label.price, label.printed_at)
                                          if x))
    ind = [("indication", indication)] if indication else []
    warn = ("warning", warning)
    unverified = any(not e.verified for e in c.used)
    pics = c.pictograms()

    if layout is Layout.LOW_VISION:
        # label 1: what it is (and the Malay original for checking); label 2: only how to take it
        first = [facility, patient, ids, drug, *ind, *originals, supply, warn]
        second = [patient, drug, *how]
        return [LabelContent(first, [], unverified, lang, layout),
                LabelContent(second, pics, unverified, lang, layout)]
    lines = [facility, patient, ids, drug, *how, *originals, *ind, supply, warn]
    return [LabelContent(lines, pics, unverified, lang, layout)]


def build_labels(labels: list[PhisLabel], lang: Language, layout: Layout,
                 table: PhraseTable) -> list[LabelContent]:
    missing: list = []
    out: list[LabelContent] = []
    for label in labels:
        out.extend(_one(label, lang, layout, table, missing))
    if missing:
        raise UnknownPhrases(missing)
    return out
