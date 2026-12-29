"""Label 1 with USP's picture of what the medicine is for, right beside the indication words.

Takes the finished words-only label 1 and re-stacks it: everything above the indication stays where it
is, the indication (and any line level with the picture) makes room, the warning stays at the bottom.
The words never go below their usual smallest size; if no readable picture fits, the label stays as it was."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QRectF

from labelkita.layout import (GAP, MARGIN, MEASURE_DPI, STEP, STYLES, TAG_INSET_X, TAG_INSET_Y, PlacedLabel,
                              PlacedPictogram, PlacedText, _aspect, _device, _height_mm, make_font, text_flags)
from labelkita.model import Layout
from PySide6.QtGui import QFontMetricsF

PICTURE_MM = 26.0        # width, biggest first
PICTURE_GOOD_MM = 20.0   # the drug name shrinks before the picture goes below this
PICTURE_MIN_MM = 14.0    # below this it is too small to read: leave it off
PICTURE_GAP = 2.5        # between the indication and the picture
_STYLES = STYLES[Layout.LOW_VISION]


def _words_width(t: PlacedText, pt: float, width: float) -> float:
    k = MEASURE_DPI / 25.4
    fm = QFontMetricsF(make_font(pt, t.bold), _device())
    return fm.boundingRect(QRectF(0, 0, width * k, 1e6), text_flags(False), t.text).width() / k


def _try(label: PlacedLabel, name: str, s: float, drug_drop: float) -> PlacedLabel | None:
    right = label.size.width - MARGIN
    full = right - MARGIN
    height = s * _aspect(name)
    warn = next((t for t in label.texts if t.role == "warning"), None)
    bottom = (warn.rect.y() if warn else label.size.height - MARGIN + GAP) - GAP
    y = MARGIN
    picture: QRectF | None = None
    out: list[PlacedText] = []
    for t in label.texts:
        if t is warn:
            out.append(t)
            continue
        pt, width = t.point_size, full * 0.98
        if t.role == "drug":
            pt = max(_STYLES["drug"].min_pt, pt - drug_drop)
        if t.role == "indication":
            width = full - s - PICTURE_GAP
            inner = width - 2 * TAG_INSET_X
            pt = min(pt, _STYLES["indication"].pt)
            low = min(pt, _STYLES["indication"].min_pt)
            while pt > low and _height_mm(t.text, pt, t.bold, inner) > height - 2 * TAG_INSET_Y:
                pt -= STEP
            h = _height_mm(t.text, pt, t.bold, inner) + 2 * TAG_INSET_Y
            tag_w = min(width, _words_width(t, pt, inner) + 2 * TAG_INSET_X)
            picture = QRectF(MARGIN + tag_w + PICTURE_GAP, y, s, height)
        else:
            if picture is not None and y < picture.bottom() + GAP:
                width = picture.x() - PICTURE_GAP - MARGIN
            h = _height_mm(t.text, pt, t.bold, width)
        if y + h > bottom + 1e-6:
            return None
        out.append(replace(t, rect=QRectF(MARGIN, y, width, h), point_size=pt))
        y += h + GAP
    if picture is None or picture.bottom() > bottom + 1e-6:
        return None
    return replace(label, texts=out, pictograms=[PlacedPictogram(name, picture)])


def with_indication_picture(label: PlacedLabel, name: str) -> PlacedLabel:
    drops = [d * STEP for d in range(int((_STYLES["drug"].pt - _STYLES["drug"].min_pt) / STEP) + 1)]
    for top, low in ((PICTURE_MM, PICTURE_GOOD_MM), (PICTURE_GOOD_MM - 1, PICTURE_MIN_MM)):
        for drop in drops:
            s = top
            while s >= low:
                placed = _try(label, name, s, drop)
                if placed is not None:
                    return placed
                s -= 1.0
    return label
