"""The USP picture for what a medicine is for (label 1), beside MyPhIS's own indication words.

USP has five: high blood pressure, lungs, heart, headache and stomach. The phrase list's
"usp_pictograms" row for an indication wins; otherwise the words below decide. No match = words only."""
from __future__ import annotations

import re

from labelkita import usp
from labelkita.phrases import PhraseTable

# (words in MyPhIS's indication, USP number). High blood pressure in the lungs is a lung problem.
_RULES = [(re.compile(rx, re.IGNORECASE), n) for rx, n in (
    (r"\b(?:asma|asthma|paru-paru|paru|copd|coad|pulmonari)\b", "63"),              # lung/respiratory problems
    (r"\b(?:darah tinggi|hipertensi|hypertension)\b(?!.*\b(?:paru|pulmonari))", "60"),  # hypertension
    (r"\bjantung\b", "75"),                                                          # heart problems
    (r"\b(?:sakit kepala|migrain|migraine)\b", "74"),                               # headaches
    (r"\b(?:gastrik|gastritis|sakit perut|ulser perut|sembelit|cirit-birit)\b", "76"),  # stomach/intestinal
)]
NUMBERS = tuple(n for _, n in _RULES)


def indication_picture(indication: str, table: PhraseTable) -> str | None:
    """"usp:60" and so on, or None. One picture only: the problem MyPhIS names first."""
    if not indication:
        return None
    row = table.lookup("usp_pictograms", indication)
    if row is not None and row.pictograms:
        return usp.usp_name(row.pictograms[0])
    hits = [(m.start(), n) for rx, n in _RULES if (m := rx.search(indication))]
    if not hits:
        return None
    n = min(hits)[1]
    return f"{usp.PREFIX}{n}" if usp.image_path(n) else None
