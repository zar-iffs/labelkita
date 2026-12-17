"""The one label LabelKita 2.0 makes: MyPhIS's Malay words, low vision (two labels per medicine),
USP pictograms only, once a day = morning picture, pictures as big as the label allows."""
from __future__ import annotations

from dataclasses import dataclass, replace

from labelkita.layout import LabelSize, PlacedLabel, layout_labels
from labelkita.model import Language, Layout, PhisLabel
from labelkita.phrases import PhraseTable
from labelkita.translate import build_labels

from .chinese_dose import chinese_dose


@dataclass
class Medicine:
    number: int                   # 1-based, in MyPhIS order
    drug: str
    labels: list[PlacedLabel]     # [what it is, how to take it]
    no_picture: tuple[str, ...]   # MyPhIS wordings USP has no picture for
    dose_not_chinese: bool = False  # Chinese dose line asked for, but this line is not in the fixed set


def build_medicines(labels: list[PhisLabel], table: PhraseTable, size: LabelSize,
                    tag_style: str = "outline", chinese_dose_line: bool = False) -> list[Medicine]:
    """Label 2 never repeats the indication (label 1 has it). chinese_dose_line: label 2's dose line in
    Chinese counting words (chinese_dose.py), small Malay check line under it. Raises layout.DoesNotFit
    when a label is too full to print."""
    contents = build_labels(labels, Language.MALAY, Layout.LOW_VISION, table, "usp",
                            morning_rule=True, picture_led=True)
    fallback = set()
    for i, lab in enumerate(labels):
        c = contents[2 * i + 1]
        lines = [(r, t) for r, t in c.lines if r != "indication"]
        zh = chinese_dose(lab.dose_line) if chinese_dose_line else None
        if chinese_dose_line and zh is None:
            fallback.add(i)
        if zh:
            lines = [x for r, t in lines for x in ((("dose", zh), ("instruction_ms", t)) if r == "dose" else ((r, t),))]
        contents[2 * i + 1] = replace(c, lines=lines)
    placed = layout_labels(contents, size, tag_style)
    out = []
    for i, lab in enumerate(labels):
        pair = contents[2 * i: 2 * i + 2]
        out.append(Medicine(i + 1, lab.drug, placed[2 * i: 2 * i + 2],
                            tuple(w for c in pair for w in c.no_picture), i in fallback))
    return out
