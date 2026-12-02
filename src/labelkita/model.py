"""Data types shared across the app. Patient data lives only in these in-memory objects."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class PhisLabel:
    page: int
    facility_name: str
    facility_address: str
    patient_name: str
    ic_number: str
    rn: str
    drug: str
    instruction_lines: list[str]
    indication: str
    quantity: str
    date: str
    prepared_by: str
    warning: str


@dataclass(frozen=True)
class InstructionSlots:
    dose: str
    unit: str
    times_per_day: str | None
    phrases: list[str]


class Language(Enum):
    MALAY = "ms"
    CHINESE = "zh"
    TAMIL = "ta"
    SEMAI = "sem"


class Layout(Enum):
    STANDARD = "standard"
    LOW_VISION = "low_vision"
    HEARING = "hearing"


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


class ReadError(Exception):
    """A PhIS PDF could not be read. The message names the page and the field."""


class UnknownPhrases(Exception):
    def __init__(self, missing: list[tuple[str, str, Language]]):
        self.missing = missing
        super().__init__(f"{len(missing)} phrase(s) need a translation: "
                         + ", ".join(f"{k} '{key}' ({lang.value})" for k, key, lang in missing))
