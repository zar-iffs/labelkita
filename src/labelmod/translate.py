"""Turn PhIS labels into the content of the new labels for a language and layout.

Never guesses: any slot without an entry (or with an empty translation) for the
chosen language is collected, and UnknownPhrases lists all of them at once.
Numbers (dose, times per day, quantity, date) are copied from PhIS verbatim.
"""
from __future__ import annotations

from .instruction import parse_instruction
from .model import Language, LabelContent, Layout, PhisLabel, PhraseEntry, UnknownPhrases
from .phrases import PhraseTable

_SEP = {Language.CHINESE: "，"}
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


def _instruction(label: PhisLabel, c: _Collector) -> tuple[str, str]:
    """Returns (dose line, other instructions). The dose line carries the numbers."""
    s = parse_instruction(label.instruction_lines)
    parts = []
    if s.dose:
        unit = c.get("unit", s.unit)
        if s.times_per_day:
            tpl = c.get("template", "dose_line", _MALAY_TEMPLATES["dose_line"])
            parts.append(tpl.format(dose=s.dose, unit=unit, tpd=s.times_per_day) if tpl else "")
        else:
            tpl = c.get("template", "dose_line_no_freq", _MALAY_TEMPLATES["dose_line_no_freq"])
            parts.append(tpl.format(dose=s.dose, unit=unit) if tpl else "")
    sep = _SEP.get(c.lang, ", ")
    phrases = sep.join(p for p in (c.get("phrase", p) for p in s.phrases) if p)
    dose = sep.join(p for p in parts if p)
    if not dose:  # no recognised dose: the whole wording goes in the prominent line
        return phrases, ""
    return dose, phrases


def _one(label: PhisLabel, lang: Language, layout: Layout, table: PhraseTable,
         missing: list) -> list[LabelContent]:
    malay = lang is Language.MALAY
    plain = malay and layout is Layout.HEARING
    c = _Collector(table, lang, required=not malay)
    original = " ".join(" ".join(l.split()) for l in label.instruction_lines)

    if malay and not plain:
        dose, instruction = original, ""
        # still pick up pictograms where the table knows the wording
        _instruction(label, c)
    else:
        dose, instruction = _instruction(label, c)
    if malay:
        indication = f"Untuk {label.indication}"
        if plain:
            c.get("indication", label.indication)
        warning = label.warning
        c.get("warning", label.warning, fallback=label.warning)
    else:
        ind = c.get("indication", label.indication)
        tpl = c.get("template", "indication")
        indication = tpl.format(x=ind) if tpl and ind else ""
        w = c.get("warning", label.warning)
        warning = f"{w} · {label.warning}"
    missing.extend(m for m in c.missing if m not in missing)

    patient = ("patient", f"Nama: {label.patient_name}")
    ic_rn = ("ic_rn", f"No. KP: {label.ic_number}   RN: {label.rn}")
    facility = [("facility", label.facility_name), ("address", label.facility_address)]
    drug = ("drug", label.drug)
    instr = ([("dose", dose)] + ([("instruction", instruction)] if instruction else [])
             + ([] if malay else [("instruction_ms", original)]))
    qty = ("quantity_date", f"Kuantiti: {label.quantity}   Tarikh: {label.date}")
    prep = ("prepared_by", f"Disediakan oleh: {label.prepared_by}")
    warn = ("warning", warning)
    unverified = any(not e.verified for e in c.used)
    pics = c.pictograms()

    if layout is Layout.LOW_VISION:
        first = [*facility, patient, ic_rn, drug, ("indication", indication), warn]
        second = [patient, drug, *instr, qty, prep]
        return [LabelContent(first, [p for p in pics if p == "keep_from_children"], unverified, lang, layout),
                LabelContent(second, [p for p in pics if p != "keep_from_children"], unverified, lang, layout)]
    lines = [*facility, patient, ic_rn, drug, *instr, ("indication", indication), qty, prep, warn]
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
