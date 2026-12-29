"""The one label LabelKita 2.0 makes: MyPhIS's Malay words, low vision (two labels per medicine),
USP pictograms only, once a day = morning picture, pictures as big as the label allows. Label 1 shows
USP's picture of what the medicine is for beside the indication (indications.py)."""
from __future__ import annotations

from dataclasses import dataclass, replace

from labelkita.layout import LabelSize, PlacedLabel, layout_labels
from labelkita.model import Language, Layout, PhisLabel
from labelkita.phrases import PhraseTable
from labelkita.translate import build_labels

from .chinese_dose import chinese_dose, split_meal
from .day_times import word_pictures
from .indications import indication_picture
from .label_one import with_indication_picture

IN_FRIDGE, DO_NOT_FREEZE = "usp:20", "usp:51"


@dataclass
class Medicine:
    number: int                   # 1-based, in MyPhIS order
    drug: str
    labels: list[PlacedLabel]     # [what it is, how to take it]
    no_picture: tuple[str, ...]   # MyPhIS wordings USP has no picture for
    dose_not_chinese: bool = False  # Chinese dose line asked for, but this line is not in the fixed set


def build_medicines(labels: list[PhisLabel], table: PhraseTable, size: LabelSize = LabelSize.STANDARD_90x60,
                    tag_style: str = "outline", chinese_dose_line: bool = False) -> list[Medicine]:
    """Label 2 never repeats the indication (label 1 has it). chinese_dose_line: label 2's dose line in
    Chinese counting words (chinese_dose.py), small Malay check line under it. Raises layout.DoesNotFit
    when a label is too full to print."""
    contents = build_labels(labels, Language.MALAY, Layout.LOW_VISION, table, "usp",
                            morning_rule=True, picture_led=True, word_pictures=word_pictures)
    fallback = set()
    for i, lab in enumerate(labels):
        c = contents[2 * i + 1]
        lines = [(r, t) for r, t in c.lines if r != "indication"]
        zh, meal = (chinese_dose(lab.dose_line) if chinese_dose_line else None), ""
        if chinese_dose_line and zh is None:
            head, meal = split_meal(lab.dose_line)
            zh = chinese_dose(head) if meal else None
        if chinese_dose_line and zh is None:
            fallback.add(i)
        if zh:
            rest = [("instruction", meal)] if meal else []
            lines = [x for r, t in lines
                     for x in ([("dose", zh), ("instruction_ms", t), *rest] if r == "dose" else [(r, t)])]
        pics = c.pictograms
        if IN_FRIDGE in pics:  # insulin: three pictures are too many; the words still say it (Zar, 2026-12-29)
            pics = [p for p in pics if p != DO_NOT_FREEZE]
        contents[2 * i + 1] = replace(c, lines=lines, pictograms=pics)
    placed = layout_labels(contents, size, tag_style)
    out = []
    for i, lab in enumerate(labels):
        pair = contents[2 * i: 2 * i + 2]
        first, second = placed[2 * i: 2 * i + 2]
        name = indication_picture(lab.indication, table)
        if name:
            first = with_indication_picture(first, name)
        out.append(Medicine(i + 1, lab.drug, [first, second],
                            tuple(w for c in pair for w in c.no_picture), i in fallback))
    return out
