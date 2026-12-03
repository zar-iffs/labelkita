"""Place the lines and pictograms of one label on the label stock.

All positions are in millimetres from the top-left of the label. Text shrinks
step by step to each role's minimum size; if it still doesn't fit the label is
refused (DoesNotFit) rather than clipped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QImage

from .model import LabelContent, Layout

FONT_DIR = Path(__file__).parent / "fonts"
FAMILIES = ["Noto Sans", "Noto Sans Tamil", "Noto Sans CJK SC"]
MEASURE_DPI = 600
MARGIN = 2.0      # mm
GAP = 0.5         # mm between lines
PICTO_GAP = 1.0   # mm
STEP = 0.5        # pt


class LabelSize(Enum):
    STANDARD_90x60 = (90.0, 60.0)
    FISICIEN_80x60 = (80.0, 60.0)

    @property
    def width(self) -> float:
        return self.value[0]

    @property
    def height(self) -> float:
        return self.value[1]


class DoesNotFit(Exception):
    def __init__(self, role: str):
        self.role = role
        super().__init__(f"The {role.replace('_', ' ')} text is too long to fit on the label")


@dataclass(frozen=True)
class Style:
    pt: float
    min_pt: float
    bold: bool = False
    center: bool = False


_SMALL = {
    "facility": Style(6.5, 4.5, bold=True, center=True),
    "address": Style(4.5, 3.5, center=True),
    "patient": Style(6, 4.5),
    "ic_rn": Style(6, 4.5),
    "quantity_date": Style(5.5, 4.5),
    "prepared_by": Style(5, 4),
    "instruction_ms": Style(5.5, 4.5),
    "notes_ms": Style(5, 4),
    "printed": Style(5, 4),
    "warning": Style(5.5, 4.5, bold=True, center=True),
}
# "dose" is the line with the numbers (e.g. 1 tablet, 2 times a day): always the biggest text.
STYLES: dict[Layout, dict[str, Style]] = {
    Layout.STANDARD: {**_SMALL, "drug": Style(8.5, 6, bold=True), "dose": Style(12, 8, bold=True),
                      "instruction": Style(10, 7, bold=True), "notes": Style(7, 5),
                      "indication": Style(7, 5.5)},
    Layout.HEARING: {**_SMALL, "drug": Style(9, 7, bold=True), "dose": Style(15, 9, bold=True),
                     "instruction": Style(12, 7.5, bold=True), "notes": Style(8, 5.5),
                     "indication": Style(8, 6)},
    Layout.LOW_VISION: {**_SMALL, "patient": Style(7, 5.5), "drug": Style(16, 12, bold=True),
                        "dose": Style(24, 12, bold=True), "instruction": Style(20, 12, bold=True),
                        "notes": Style(12, 7, bold=True),
                        "indication": Style(14, 12, bold=True), "warning": Style(7, 5, bold=True, center=True)},
}
# Low vision label 2 is about how to take the medicine; the drug name is already big on label 1.
LOW_VISION_SECOND = {**STYLES[Layout.LOW_VISION], "drug": Style(9, 7, bold=True)}
PICTO_MM = {Layout.STANDARD: 11.0, Layout.HEARING: 15.0, Layout.LOW_VISION: 15.0}
PICTO_MIN_MM = 6.0


@dataclass(frozen=True)
class PlacedText:
    role: str
    text: str
    rect: QRectF
    point_size: float
    bold: bool
    center: bool


@dataclass(frozen=True)
class PlacedPictogram:
    name: str
    rect: QRectF


@dataclass(frozen=True)
class PlacedLabel:
    texts: list[PlacedText]
    pictograms: list[PlacedPictogram]
    size: LabelSize
    unverified: bool


_fonts_loaded = False


def ensure_fonts() -> None:
    global _fonts_loaded
    if _fonts_loaded:
        return
    if QGuiApplication.instance() is None:
        raise RuntimeError("a Qt application must exist before laying out labels")
    for f in sorted(FONT_DIR.glob("*.[ot]t[fc]")):
        QFontDatabase.addApplicationFont(str(f))
    _fonts_loaded = True


def make_font(pt: float, bold: bool) -> QFont:
    """Fonts are sized in pixels of a 600 dpi grid; painters scale that grid to the real device.

    This makes line wrapping identical on screen, PDF and every printer resolution, so text
    measured here is drawn exactly the same everywhere (no clipped words).
    """
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPixelSize(max(1, round(pt * MEASURE_DPI / 72)))
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    f.setBold(bold)
    return f


_measure_img: QImage | None = None


def _device() -> QImage:
    global _measure_img
    if _measure_img is None:
        _measure_img = QImage(1, 1, QImage.Format.Format_RGB32)
        dpm = round(MEASURE_DPI / 0.0254)
        _measure_img.setDotsPerMeterX(dpm)
        _measure_img.setDotsPerMeterY(dpm)
    return _measure_img


def text_flags(center: bool) -> int:
    return int((Qt.AlignmentFlag.AlignHCenter if center else Qt.AlignmentFlag.AlignLeft)
               | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap)


def _height_mm(text: str, pt: float, bold: bool, width_mm: float) -> float:
    fm = QFontMetricsF(make_font(pt, bold), _device())
    px = MEASURE_DPI / 25.4
    r = fm.boundingRect(QRectF(0, 0, width_mm * px, 1e6), text_flags(False), text)
    if r.width() > width_mm * px + 0.5:  # a single unbreakable word wider than the space
        return float("inf")
    return r.height() / px


_BREAKABLE_ROLES = {"dose", "instruction", "notes"}


def _width_mm(text: str, pt: float, bold: bool) -> float:
    fm = QFontMetricsF(make_font(pt, bold), _device())
    return fm.horizontalAdvance(text) / (MEASURE_DPI / 25.4)


def _with_breaks(role: str, text: str, pt: float, bold: bool, width_mm: float) -> str:
    """If an instruction doesn't fit on one line, break it after its commas so that numbers stay
    with their words (e.g. never "2" on one line and "次" on the next)."""
    if role not in _BREAKABLE_ROLES:
        return text
    text = re.sub(r"(\d) (?=\S)", "\\1\u00a0", text)  # keep "1 tablet" together
    if "\n" in text or _width_mm(text, pt, bold) <= width_mm:
        return text
    return text.replace("，", "，\n").replace(", ", ",\n")


def layout_label(c: LabelContent, size: LabelSize) -> PlacedLabel:
    ensure_fonts()
    roles = {r for r, _ in c.lines}
    styles = LOW_VISION_SECOND if c.layout is Layout.LOW_VISION and "dose" in roles else STYLES[c.layout]
    lines = [(r, t) for r, t in c.lines if t]
    avail_h = size.height - 2 * MARGIN

    pics: list[PlacedPictogram] = []
    text_w = size.width - 2 * MARGIN
    if c.pictograms:
        n = len(c.pictograms)
        s = min(PICTO_MM[c.layout], (avail_h - PICTO_GAP * (n - 1)) / n)
        s = max(s, PICTO_MIN_MM)
        per_col = max(1, int((avail_h + PICTO_GAP) // (s + PICTO_GAP)))
        cols = -(-n // per_col)
        text_w -= cols * (s + PICTO_GAP)
        x0 = size.width - MARGIN - cols * (s + PICTO_GAP) + PICTO_GAP
        for i, name in enumerate(c.pictograms):
            col, row = divmod(i, per_col)
            pics.append(PlacedPictogram(name, QRectF(x0 + col * (s + PICTO_GAP), MARGIN + row * (s + PICTO_GAP), s, s)))

    text_w *= 0.98  # small safety margin; text is drawn in exactly the width it was measured in
    pts = [styles[r].pt for r, _ in lines]

    def shown():
        return [_with_breaks(r, t, pt, styles[r].bold, text_w) for (r, t), pt in zip(lines, pts)]

    def heights():
        return [_height_mm(t, pt, styles[r].bold, text_w) for (r, _), t, pt in zip(lines, shown(), pts)]

    hs = heights()
    while sum(hs) + GAP * (len(lines) - 1) > avail_h:
        shrunk = False
        for i, (r, _) in enumerate(lines):
            if pts[i] - STEP >= styles[r].min_pt - 1e-9:
                pts[i] -= STEP
                shrunk = True
        if not shrunk:
            worst = max(range(len(lines)), key=lambda i: hs[i])
            raise DoesNotFit(lines[worst][0])
        hs = heights()

    placed: list[PlacedText] = []
    y = MARGIN
    spare = avail_h - (sum(hs) + GAP * (len(lines) - 1))
    for i, ((r, _), t, pt, h) in enumerate(zip(lines, shown(), pts, hs)):
        if r == "warning" and i == len(lines) - 1:
            y += spare  # warning sits at the bottom edge
        st = styles[r]
        placed.append(PlacedText(r, t, QRectF(MARGIN, y, text_w, h), pt, st.bold, st.center))
        y += h + GAP
    return PlacedLabel(placed, pics, size, c.unverified)
