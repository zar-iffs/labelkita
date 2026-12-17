"""Data types shared across the app. Patient data lives only in these in-memory objects."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class PhisLabel:
    """One MyPhIS drug label (one PDF page), field by field, exactly as printed."""
    page: int
    facility: str            # clinic name and phone, top line
    patient_name: str
    ref_no: str              # MyPhIS reference number printed under the name
    clinic: str              # e.g. "Klinik Pesakit Luar"
    ic_number: str           # as printed (MyPhIS masks most digits)
    drug: str
    dose_line: str           # e.g. "Ambil 1 biji 2 kali sehari"
    route: str               # e.g. "Dibawah Kulit"; "" when MyPhIS prints "-"
    how_to_use: str          # e.g. "Sila ambil ubat SELEPAS makan"; "" when absent
    notes: str               # cautions such as storage; "" when absent
    indication: str          # "" when MyPhIS prints "-"
    period: str              # e.g. "08/07/25-11/07/25 [3 hari]"
    quantity: str            # e.g. "30 biji"
    price: str               # e.g. "RM12.00"; "" when absent
    warning: str             # e.g. "UBAT TERKAWAL JAUHI DARIPADA KANAK-KANAK"
    printed_at: str          # MyPhIS print date and time


@dataclass(frozen=True)
class InstructionSlots:
    dose: str
    unit: str
    times_per_day: str | None
    phrases: list[str]
    verb: str = ""


class Language(Enum):
    MALAY = "ms"
    CHINESE = "zh"
    TAMIL = "ta"
    SEMAI = "sem"


class Layout(Enum):
    STANDARD = "standard"
    LOW_VISION = "low_vision"


@dataclass(frozen=True)
class PhraseEntry:
    key: str
    kind: str  # unit | phrase | indication | warning | template
    zh: str = ""
    ta: str = ""
    sem: str = ""
    plain_ms: str = ""
    pictograms: list[str] = field(default_factory=list)
    added_by: str = ""
    verified_by: str = ""
    source: str = "master"  # master | local

    @property
    def verified(self) -> bool:
        return bool(self.verified_by.strip())

    def text_for(self, lang: Language) -> str:
        return {Language.CHINESE: self.zh, Language.TAMIL: self.ta,
                Language.SEMAI: self.sem, Language.MALAY: self.plain_ms}[lang]


@dataclass(frozen=True)
class LabelContent:
    lines: list[tuple[str, str]]
    pictograms: list[str]
    unverified: bool
    language: Language
    layout: Layout
    captions: dict[str, str] = field(default_factory=dict)  # pictogram name -> small text under it
    picture_first: bool = False  # words the pictures already say are left off; pictures grow
    today: "LabelContent | None" = None  # picture first: the same label as today, whose word sizes are the floor
    # LabelKita 2.0 only (off in 0.1.x): pictures start big and the words make room (layout.PICTO_LED_*)
    picture_led: bool = False
    # LabelKita 2.0 only: MyPhIS wordings on this label that the USP set has no picture for (shown on screen)
    no_picture: tuple[str, ...] = ()


class ReadError(Exception):
    """A MyPhIS PDF could not be read. The message names the page and the field."""


class UnknownPhrases(Exception):
    def __init__(self, missing: list[tuple[str, str, Language]]):
        self.missing = missing
        super().__init__(f"{len(missing)} phrase(s) need a translation: "
                         + ", ".join(f"{k} '{key}' ({lang.value})" for k, key, lang in missing))
