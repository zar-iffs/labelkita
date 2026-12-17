"""The one label LabelKita 2.0 makes: MyPhIS's Malay words, low vision (two labels per medicine),
USP pictograms only, once a day = morning picture, pictures as big as the label allows."""
from __future__ import annotations

from dataclasses import dataclass

from labelkita.layout import LabelSize, PlacedLabel, layout_labels
from labelkita.model import Language, Layout, PhisLabel
from labelkita.phrases import PhraseTable
from labelkita.translate import build_labels


@dataclass
class Medicine:
    number: int                   # 1-based, in MyPhIS order
    drug: str
    labels: list[PlacedLabel]     # [what it is, how to take it]
    no_picture: tuple[str, ...]   # MyPhIS wordings USP has no picture for


def build_medicines(labels: list[PhisLabel], table: PhraseTable, size: LabelSize,
                    tag_style: str = "outline") -> list[Medicine]:
    """Raises layout.DoesNotFit when a label is too full to print."""
    contents = build_labels(labels, Language.MALAY, Layout.LOW_VISION, table, "usp",
                            morning_rule=True, picture_led=True)
    placed = layout_labels(contents, size, tag_style)
    out = []
    for i, lab in enumerate(labels):
        pair = contents[2 * i: 2 * i + 2]
        out.append(Medicine(i + 1, lab.drug, placed[2 * i: 2 * i + 2],
                            tuple(w for c in pair for w in c.no_picture)))
    return out
