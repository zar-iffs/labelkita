"""Turn MyPhIS labels into the content of the new labels for a language and layout.

Never guesses: any slot without an entry (or with an empty translation) for the
chosen language is collected, and UnknownPhrases lists all of them at once.
Numbers (dose, times per day, quantity, dates) are copied from MyPhIS verbatim.

A translation of "-" means "print no words for this in the selected language": the
pictograms (and their captions) carry it instead, and the small Malay original line
still shows the MyPhIS wording so staff can check. Pictograms may carry a caption, written
"name[caption key]" in the table, e.g. "before_food[30 min]"; the caption is looked up
as kind "caption" in the selected language.

With the USP pictogram set chosen, each of our pictograms is swapped for its USP
equivalent (see usp.py) and ones USP lacks are left off: USP and LabelKita pictograms are
never mixed. A kind "usp_pictograms" row names the USP pictograms for a MyPhIS wording in
USP mode, including ones LabelKita has no drawing of its own for (usp.USP_ONLY).
A "-" entry whose pictograms the chosen set cannot show prints words instead: its
kind "usp_words" entry in the selected language, else its plain Malay wording.

Left off every new label to make room: the reference number (MRN), the department,
the supply period, the price and the print time. The warning line stays in Malay only.

Kept short so what matters stands out (2026-12-16):
- a MyPhIS sentence with a kind "omit" entry in the table (e.g. the generic "take as your doctor
  or pharmacist says") is left off every label and the Malay check line;
- an instruction that shows the same pictograms as an earlier one that already printed words
  (e.g. "Dititis dalam telinga" after "Dalam Telinga Kanan dan Kiri") prints no words of its own;
- a verb with a kind "omit_verb" entry (e.g. "Ambil", take) is left off the dose line;
- the indication tag prints just what it's for; the frame shows what it is.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace

from .dose_grid import DEFAULT_RULE, ROLE as GRID_ROLE, TIMES, dose_grid
from .instruction import parse_instruction
from .model import Language, LabelContent, Layout, PhisLabel, PhraseEntry, UnknownPhrases
from .phrases import PhraseTable, norm
from . import usp

OMIT = "-"
GRID_PICTO = "grid:"  # picture first: the dose grid drawn as a picture, "grid:6|||"
_PICTO = re.compile(r"^(?P<name>[^\[\]]+?)\s*(?:\[(?P<caption>[^\[\]]*)\])?$")
_SEP = {Language.CHINESE: "，"}
_COLON = {Language.CHINESE: "："}
# Malay wording used when the table has no plain_ms template (Malay is the source, so this is not a guess).
_MALAY_TEMPLATES = {"dose_line": "{dose} {unit}, {tpd} kali sehari", "dose_line_no_freq": "{dose} {unit}"}
MALAY_INDICATION = "Untuk: {x}"  # the indication in MyPhIS's own Malay words, in the check line
OMIT_KIND = "omit"
USP_PICTOGRAMS_KIND = "usp_pictograms"  # which USP pictograms show a MyPhIS wording in USP mode  # a MyPhIS sentence that is left off every label


# Picture first (preview, 2026-12-16): a selected-language line is left off when the pictures on
# the label already say all of it; the small Malay check line still has the MyPhIS wording.
# Words stay for MyPhIS wording that says more than its picture does:
KEEP_WORDS = {
    "dalam telinga kanan dan kiri",                  # the ear picture does not show "both ears"
    "jangan berhenti ambil ubat dengan tiba-tiba",   # a calendar is not "do not stop suddenly"
    "basuh tangan sebelum dan selepas guna",         # the tap does not show "before and after"
}
# Pictures that show how the medicine goes in: with one drawn, the dose line drops its verb.
ROUTE_PICTOGRAMS = {"inject_under_skin", "insert_rectal", "ear_drops", "eye_drops", "nose_spray",
                    "inhaler", "apply_on_skin", "under_tongue"}


def omitted(table: PhraseTable, text: str) -> bool:
    """True if this MyPhIS sentence is on the table's list of low-value wording to leave off."""
    return bool(text) and table.lookup(OMIT_KIND, text.rstrip(". ")) is not None


def omitted_verb(table: PhraseTable, verb: str) -> bool:
    """True if this dose-line verb (e.g. "Ambil", take) is left off the dose line: kind "omit_verb".
    (A separate kind, so older app versions that download this phrase list keep the verb.)"""
    return bool(verb) and table.lookup("omit_verb", verb) is not None


def _picto_names(e: PhraseEntry | None) -> frozenset[str]:
    if e is None:
        return frozenset()
    return frozenset(m["name"].strip() for m in (_PICTO.match(t.strip()) for t in e.pictograms) if m)


def _instruction_items(label: PhisLabel, table: PhraseTable) -> list[tuple[str, str]]:
    """(kind, MyPhIS words) of each instruction besides the dose, in order, without omitted ones."""
    s = parse_instruction([label.dose_line])
    items = [("phrase", p) for p in s.phrases]
    if label.route:
        items.append(("route", label.route))
    if label.how_to_use:
        items.append(("phrase", label.how_to_use))
    return [(k, x) for k, x in items if not omitted(table, x)]


def _dedupe(items: list[tuple[str, str]], words: list[str], table: PhraseTable) -> list[bool]:
    """Which items print words: one that shows the same pictograms as an earlier item that
    printed words says nothing new (the patient sees one picture and one wording)."""
    keep, said = [], []
    for (kind, key), w in zip(items, words):
        pics = _picto_names(table.lookup(kind, key))
        dup = bool(w) and (w in [x for x, k in zip(words, keep) if k]
                           or (pics and any(pics <= p for p in said)))
        keep.append(bool(w) and not dup)
        if w and not dup and pics:
            said.append(pics)
    return keep


class _Collector:
    def __init__(self, table: PhraseTable, lang: Language, required: bool, use_usp: bool = False,
                 picture_first: bool = False, word_pictures: Callable[[str], list[str]] | None = None):
        self.table, self.lang, self.required, self.use_usp = table, lang, required, use_usp
        self.word_pictures = word_pictures
        self.picture_first = picture_first
        self.missing: list[tuple[str, str, object]] = []
        self.used: list[PhraseEntry] = []
        self.no_picture: list[str] = []  # USP mode: MyPhIS wordings with a picture USP lacks

    def _note_no_picture(self, kind: str, key: str, e: PhraseEntry | None) -> None:
        if not self.use_usp or kind not in ("phrase", "route") or e is None or key in self.no_picture:
            return
        if any(self._draw_name(n) is None for n, _ in self._picto_tokens(e)):
            self.no_picture.append(key)

    def _from_words(self, kind: str, key: str) -> None:
        """LabelKita 2.0 only (word_pictures given): a how-to-take wording the phrase list doesn't have
        gets the USP pictograms its own words call for. A part with none is noted in no_picture, so a
        missing picture is never silent."""
        for part in (p.strip() for p in key.split(",")):
            if not part:
                continue
            known = self.table.lookup(kind, part)
            names = [] if known else [*self.word_pictures(part), *usp.keyword_names(part)]
            e = known or PhraseEntry(part, "words", pictograms=names, verified_by="MyPhIS wording")
            self.used.append(e)
            tokens = self._picto_tokens(e)
            if (not known and not tokens) or any(self._draw_name(n) is None for n, _ in tokens):
                if part not in self.no_picture:
                    self.no_picture.append(part)

    def get(self, kind: str, key: str, fallback: str | None = None) -> str:
        e = self.table.resolve(kind, key, self.lang)
        self._note_no_picture(kind, key, e)
        if e is None and self.word_pictures is not None and self.use_usp and kind in ("phrase", "route"):
            self._from_words(kind, key)
        text = e.text_for(self.lang) if e else ""
        if e and text.strip() == OMIT:
            self.used.append(e)  # no words in this language; its pictograms say it
            if any(self._draw_name(n) is None for n, _ in self._picto_tokens(e)):
                return self._usp_words(key, e)  # this set cannot show it: words instead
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

    def said_by_pictures(self, kind: str, key: str) -> bool:
        """Picture first: every pictogram of this MyPhIS wording is drawn in the chosen set, and
        its wording says nothing more than the pictures (KEEP_WORDS)."""
        if not self.picture_first or norm(key) in {norm(k) for k in KEEP_WORDS}:
            return False
        e = self.table.lookup(kind, key)
        toks = self._picto_tokens(e) if e else []
        return bool(toks) and all(self._draw_name(n) is not None for n, _ in toks)

    def get_words(self, kind: str, key: str) -> str:
        """Like get(), but no words when the pictures say it all (the pictograms still show)."""
        w = self.get(kind, key)
        return "" if w and self.said_by_pictures(kind, key) else w

    def drawn(self) -> set[str]:
        return {n for e in self.used for n, _ in self._picto_tokens(e) if self._draw_name(n) is not None}

    def _usp_words(self, key: str, e: PhraseEntry) -> str:
        """Words for a "-" phrase when the USP set has no pictogram for it: kind "usp_words" in
        the selected language, else the plain Malay wording."""
        w = self.table.resolve("usp_words", key, self.lang)
        text = w.text_for(self.lang).strip() if w else ""
        if text and text != OMIT:
            self.used.append(w)
            return text
        return e.plain_ms or key

    @staticmethod
    def _tokens(e: PhraseEntry) -> list[tuple[str, str]]:
        """(name, caption key) for each pictogram of an entry."""
        out = []
        for token in e.pictograms:
            m = _PICTO.match(token.strip())
            if m:
                out.append((m["name"].strip(), (m["caption"] or "").strip()))
        return out

    def _picto_tokens(self, e: PhraseEntry) -> list[tuple[str, str]]:
        """The pictograms to show for an entry. In USP mode a kind "usp_pictograms" row for the
        same MyPhIS wording, if there is one, says which USP pictograms show it instead (a
        separate kind, so older app versions that download this phrase list ignore it)."""
        if self.use_usp and e.kind != USP_PICTOGRAMS_KIND:
            row = self.table.lookup(USP_PICTOGRAMS_KIND, e.key)
            if row is not None and row.pictograms:
                return self._tokens(row)
            if e.kind in ("phrase", "route"):  # what the MyPhIS words themselves say (usp.KEYWORDS)
                return self._tokens(e) + [(n, "") for n in usp.keyword_names(e.key)]
        return self._tokens(e)

    def _draw_name(self, name: str) -> str | None:
        """What to draw for a pictogram name in the chosen set; None when that set has none
        (a USP-only name is never drawn with our set)."""
        if self.use_usp:
            return usp.usp_name(name)
        return None if name in usp.USP_ONLY else name

    def our_names(self) -> list[str]:
        """LabelKita's own pictogram names for what this label says (before any USP swap)."""
        out: list[str] = []
        for e in self.used:
            out.extend(n for n, _ in self._tokens(e) if n not in out)
        return out

    def pictograms(self) -> tuple[list[str], dict[str, str]]:
        """Pictogram names in order of use, and the caption to print under each one that has one."""
        out, captions = self._pictograms()
        if self.use_usp:
            wash = any(n == "wash_hands_before_after" for e in self.used for n, _ in self._picto_tokens(e))
            out = usp.combine(out, wash)
        return out, captions

    def _pictograms(self) -> tuple[list[str], dict[str, str]]:
        out: list[str] = []
        captions: dict[str, str] = {}
        for e in list(self.used):
            for name, cap in self._picto_tokens(e):
                name = self._draw_name(name)
                if name is None:
                    continue  # USP has no such pictogram: words only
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
    items = _instruction_items(label, c.table)
    words = [c.get_words(kind, key) for kind, key in items]
    no_verb = omitted_verb(c.table, s.verb) or (c.picture_first and bool(ROUTE_PICTOGRAMS & c.drawn()))
    dose = ""
    if s.dose:
        verb = "" if no_verb else c.get("verb", s.verb)
        unit = c.get("unit", s.unit)
        if s.times_per_day:
            tpl = c.get("template", "dose_line", _MALAY_TEMPLATES["dose_line"])
            body = tpl.format(dose=s.dose, unit=unit, tpd=s.times_per_day) if tpl else ""
        else:
            tpl = c.get("template", "dose_line_no_freq", _MALAY_TEMPLATES["dose_line_no_freq"])
            body = tpl.format(dose=s.dose, unit=unit) if tpl else ""
        if body and no_verb:  # e.g. "Ambil" (take): the numbers say it; or a picture shows how
            dose = body
        else:
            dose = f"{verb}{_COLON.get(c.lang, ': ')}{body}" if verb and body else ""
    extra = [w for w, k in zip(words, _dedupe(items, words, c.table)) if k]
    if not s.dose:  # no recognised dose: the whole wording goes in the prominent line
        return sep.join(extra), []
    return dose, extra


def _malay_instruction(label: PhisLabel, table: PhraseTable) -> str:
    """Route and how-to-use as MyPhIS wrote them, without omitted or repeated wording."""
    items = [(k, x) for k, x in _instruction_items(label, table) if x in (label.route, label.how_to_use)]
    words = [x for _, x in items]
    return " · ".join(w for w, k in zip(words, _dedupe(items, words, table)) if k)


def _malay_notes(label: PhisLabel, table: PhraseTable) -> str:
    return " ".join(n if n.endswith(":") else n + "." for n in sentences(label.notes) if not omitted(table, n))


def _original(label: PhisLabel, table: PhraseTable) -> str:
    """The Malay wording as MyPhIS printed it (less omitted or repeated wording), in small type so
    the pharmacist can check the translation. The dose line is always exactly as MyPhIS printed it."""
    ind = MALAY_INDICATION.format(x=label.indication) if label.indication else ""
    parts = (label.dose_line, _malay_instruction(label, table), _malay_notes(label, table), ind)
    return " · ".join(x for x in parts if x)


def _malay_dose(label: PhisLabel, table: PhraseTable) -> str:
    """MyPhIS's dose line; without its verb when the table says to leave that verb off."""
    s = parse_instruction([label.dose_line])
    if s.dose and omitted_verb(table, s.verb):
        return " ".join(label.dose_line.split())[len(s.verb):].strip()
    return label.dose_line


def _usp_schedule(slots, ours: list[str], pics: list[str], once_morning: bool = False) -> list[str]:
    """In USP mode, show USP's "Take n times a day" pictogram where LabelKita would draw its dose
    grid with the usual times (2, 3 or 4 times a day); it then also stands for "take with meals"
    (its "with meals" version) and for the morning and bedtime pictograms it shows."""
    cells = dose_grid(slots.dose, slots.unit, slots.times_per_day, ours)
    if not cells:
        return pics
    n = int(slots.times_per_day)
    times = tuple(t for t, v in zip(TIMES, cells.split("|")) if v)
    if times != DEFAULT_RULE.get(n):
        return pics  # unusual times: USP's grids would show the wrong ones
    if n == 1 and once_morning:  # once a day = morning (Zar's rule): USP 67 "Take in the morning"
        name = usp.usp_name("morning")
        return pics if name is None else [name] + [p for p in pics if p != name]
    with_meals = "with_food" in ours
    name = usp.schedule_name(n, with_meals)
    if name is None:
        return pics
    said = {usp.usp_name(t) for t in TIMES}
    if with_meals and name[len(usp.PREFIX):] == usp.SCHEDULE_WITH_MEALS[n]:
        said.add(usp.usp_name("with_food"))
    return [name] + [p for p in pics if p not in said]


def _one(label: PhisLabel, lang: Language, layout: Layout, table: PhraseTable,
         missing: list, use_usp: bool = False,
         malay_indications: frozenset[str] = frozenset(), picture_first: bool = False,
         morning_rule: bool = False, picture_led: bool = False,
         word_pictures: Callable[[str], list[str]] | None = None) -> list[LabelContent]:
    malay = lang is Language.MALAY
    c = _Collector(table, lang, required=not malay, use_usp=use_usp, picture_first=picture_first and not malay,
                   word_pictures=word_pictures)
    sep = _SEP.get(lang, ", ")

    malay_for_now = False
    if malay:  # Malay is the source: print it as MyPhIS wrote it, but still pick up pictograms
        _instruction(label, c)
        for n in sentences(label.notes):
            if not omitted(table, n):
                c.get("phrase", n)
        dose = _malay_dose(label, table)
        instruction = _malay_instruction(label, table)
        notes = _malay_notes(label, table)
        indication = label.indication
        warning = label.warning
    else:
        dose, extra = _instruction(label, c)
        instruction = sep.join(extra)
        notes = sep.join(x for x in (c.get_words("phrase", n) for n in sentences(label.notes)
                                     if not omitted(table, n)) if x)
        indication = ""
        if label.indication and norm(label.indication) in malay_indications:
            e = table.resolve("indication", label.indication, lang)
            malay_for_now = not (e and e.text_for(lang).strip())
        if malay_for_now:  # no translation yet: the pharmacist chose to print MyPhIS's Malay words
            indication = label.indication
        elif label.indication:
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
    if c.use_usp:  # the dose grid is LabelKita's own drawing, so never on a USP label (no mixing)
        grid = ""
        pics = _usp_schedule(slots, c.our_names(), pics, once_morning=c.picture_first or morning_rule)
    else:
        grid = dose_grid(slots.dose, slots.unit, slots.times_per_day, pics)
    if grid:  # the grid shows the times, so the separate time-of-day pictograms go
        pics = [p for p in pics if p not in TIMES]
        if c.picture_first:  # the grid shows how many and when: the dose line's words go, and
            dose = ""        # the grid sits first in the picture column on the right
            pics = [GRID_PICTO + grid] + pics
            grid = ""
    how = ([("dose", dose)] + ([(GRID_ROLE, grid)] if grid else [])
           + ([("instruction", instruction)] if instruction else [])
           + ([("notes", notes)] if notes else []))
    originals = [] if malay else [("instruction_ms", _original(label, table))]
    printed_date = label.printed_at.split(" ")[0] if label.printed_at else ""  # date only, no time
    supply = ("quantity_date", "   ".join(x for x in (label.quantity, printed_date) if x))
    ind = [("indication", indication)] if indication else []
    warn = ("warning", warning)
    unverified = any(not e.verified for e in c.used) or malay_for_now

    if layout is Layout.LOW_VISION:
        # label 1: what it is (and the Malay original for checking); label 2: only how to take it
        first = [facility, patient, ids, drug, *ind, *originals, supply, warn]
        second = [patient, drug, *ind, *how]  # a small repeat of what it's for
        out = [LabelContent(first, [], unverified, lang, layout, picture_first=c.picture_first),
               LabelContent(second, pics, unverified, lang, layout, captions, c.picture_first)]
    else:
        lines = [facility, patient, ids, drug, *ind, *how, *originals, supply, warn]
        out = [LabelContent(lines, pics, unverified, lang, layout, captions, c.picture_first)]
    if picture_led or morning_rule:  # LabelKita 2.0: on the how-to-take label (the one with pictures)
        out[-1] = replace(out[-1], picture_led=picture_led, no_picture=tuple(c.no_picture))
    missing.extend(m for m in c.missing if m not in missing)
    return out


def build_labels(labels: list[PhisLabel], lang: Language, layout: Layout,
                 table: PhraseTable, pictogram_set: str = "ours",
                 malay_indications: frozenset[str] = frozenset(),
                 picture_first: bool = True, morning_rule: bool = False,
                 picture_led: bool = False,
                 word_pictures: Callable[[str], list[str]] | None = None) -> list[LabelContent]:
    """pictogram_set: "ours" (LabelKita's own) or "usp" (the imported USP set).
    malay_indications: MyPhIS indications (normalised) that have no translation yet and that the
    pharmacist chose to print in Malay for now (MyPhIS's own words in the tag); such labels are marked unverified.
    picture_first: leave off selected-language words that the pictures already say (Zar, 2026-12-16;
    on every label size).
    morning_rule, picture_led: LabelKita 2.0 only (off for 0.1.x). morning_rule: once a day shows
    USP 67 "Take in the morning" in Malay too. picture_led: label 2 starts with big pictures and its
    words make room (layout.PICTO_LED_MM). Either one also fills LabelContent.no_picture.
    word_pictures: LabelKita 2.0 only. Gives the pictogram names for a MyPhIS wording that is not in the
    phrase list (e.g. "setiap pagi"); without it such wording shows no picture and is not reported."""
    use_usp = pictogram_set == "usp"
    missing: list = []
    out: list[LabelContent] = []
    for label in labels:
        new = _one(label, lang, layout, table, missing, use_usp, malay_indications, picture_first,
                   morning_rule, picture_led, word_pictures)
        if picture_first and lang is not Language.MALAY:
            today = _one(label, lang, layout, table, [], use_usp, malay_indications)
            new = [replace(n, today=t) for n, t in zip(new, today)]
        out.extend(new)
    if missing:
        raise UnknownPhrases(missing)
    return out
