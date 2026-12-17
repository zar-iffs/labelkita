"""Place the lines and pictograms of one label on the label stock.

All positions are in millimetres from the top-left of the label. Text shrinks
step by step to each role's minimum size; if it still doesn't fit the label is
refused (DoesNotFit) rather than clipped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QImage, QImageReader

from .dose_grid import ASPECT as GRID_ASPECT, ROLE as GRID_ROLE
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
                      "indication": Style(9, 5, bold=True)},
    Layout.LOW_VISION: {**_SMALL, "patient": Style(7, 5.5), "drug": Style(16, 12, bold=True),
                        "dose": Style(24, 12, bold=True), "instruction": Style(20, 12, bold=True),
                        "notes": Style(12, 7, bold=True),
                        "indication": Style(16, 12, bold=True), "warning": Style(7, 5, bold=True, center=True)},
}
# The dose grid is a drawing: for it, pt and min_pt are its height in millimetres.
STYLES[Layout.STANDARD][GRID_ROLE] = Style(10, 7)
STYLES[Layout.LOW_VISION][GRID_ROLE] = Style(18, 10)
# Low vision label 2 is about how to take the medicine; the drug name is already big on label 1.
LOW_VISION_SECOND = {**STYLES[Layout.LOW_VISION], "drug": Style(9, 7, bold=True),
                     "indication": Style(11, 5, bold=True)}
# The indication ("what it's for") is printed as a tag: in a black frame ("outline", the default,
# safe on any label printer) or white on black ("black"). Both take exactly the same room: the
# layout sets aside the padding and frame, in mm, around the words.
TAG_ROLES = {"indication"}
TAG_STYLES = ("outline", "black")
TAG_PAD_X = 0.9
TAG_PAD_Y = 0.3
TAG_FRAME = 0.45
TAG_RADIUS = 0.8
TAG_INSET_X = TAG_PAD_X + TAG_FRAME
TAG_INSET_Y = TAG_PAD_Y + TAG_FRAME
# Pictogram width in mm. Each label gets the biggest size from PICTO_MM down to PICTO_FLOOR_MM
# at which no line of words is smaller than with PICTO_FLOOR_MM pictograms (words come first).
# A USP pictogram is drawn this wide too (taller, because its English caption sits under the
# picture), so both sets look about the same size.
PICTO_MM = {Layout.STANDARD: 16.0, Layout.LOW_VISION: 22.0}
# Standard pictures may then grow up to this size, but only into room no words would use.
PICTO_BONUS_MM = {Layout.STANDARD: 20.0}
PICTO_FLOOR_MM = {Layout.STANDARD: 11.0, Layout.LOW_VISION: 15.0}
PICTO_STEP_MM = 1.0
PICTO_MIN_MM = 6.0
# Picture first: the words the pictures say are gone, so pictures may grow up to this size (the
# dose grid is then the first picture in the column).
PICTO_MM_PF = {Layout.STANDARD: 22.0, Layout.LOW_VISION: 26.0}
PICTO_BONUS_MM_PF = {Layout.STANDARD: 28.0, Layout.LOW_VISION: 30.0}
# LabelKita 2.0 only (LabelContent.picture_led): pictures start this big and the words make room. If
# the words would go below their smallest size, the floor steps down 1 mm at a time to PICTO_FLOOR_MM.
PICTO_LED_MM = {Layout.STANDARD: 22.0, Layout.LOW_VISION: 28.0}
PICTO_LED_FLOOR_MM = {Layout.STANDARD: 18.0, Layout.LOW_VISION: 24.0}
CAPTION_PT = {Layout.STANDARD: 7.0, Layout.LOW_VISION: 10.0}
# Room left over after everything fits goes to what matters most: the dose line first, then the
# instructions grow (half a point at a time) up to these sizes. They never grow past
# what fits or onto more lines than before, and a line that had to shrink never grows.
GROW_PT = {Layout.STANDARD: {"dose": 15, "instruction": 12},
           Layout.LOW_VISION: {"dose": 28, "instruction": 22}}
# Bigger pictograms may not make these lines smaller; the small print (clinic, IC number, quantity,
# Malay check line, warning) may shrink to its own minimum to make room for them.
KEY_ROLES = {"drug", "indication", "dose", "instruction", "notes", "patient"}
CAPTION_MIN_PT = 5.5  # below this a caption is left off rather than printed hard to read


@dataclass(frozen=True)
class PlacedText:
    role: str
    text: str
    rect: QRectF
    point_size: float
    bold: bool
    center: bool
    tag: bool = False   # rect is the whole tag; the words sit inside tag_inner(rect)


def tag_inner(r: QRectF) -> QRectF:
    """Where a tag's words go inside its rect."""
    return r.adjusted(TAG_INSET_X, TAG_INSET_Y, -TAG_INSET_X, -TAG_INSET_Y)


@dataclass(frozen=True)
class PlacedPictogram:
    name: str
    rect: QRectF
    caption: str = ""                       # small text under the pictogram, e.g. "30 min"
    caption_rect: QRectF | None = None
    caption_pt: float = 0.0


@dataclass(frozen=True)
class PlacedLabel:
    texts: list[PlacedText]
    pictograms: list[PlacedPictogram]
    size: LabelSize
    unverified: bool
    tag_style: str = "outline"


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


def _caption_fit(text: str, layout: Layout, width_mm: float) -> tuple[float, float] | None:
    """Largest caption size (pt) that fits on one line under a pictogram, and its height in mm;
    None if even the smallest readable size doesn't fit (the caption is then left off)."""
    pt = CAPTION_PT[layout]
    while pt > CAPTION_MIN_PT and _width_mm(text, pt, True) > width_mm:
        pt -= STEP
    if _width_mm(text, pt, True) > width_mm:
        return None
    fm = QFontMetricsF(make_font(pt, True), _device())
    return pt, fm.height() / (MEASURE_DPI / 25.4)


def _aspect(name: str) -> float:
    """Height / width of a pictogram as drawn: 1 for LabelKita's square SVGs, the image's own
    shape for a USP GIF (drawn whole, never cropped or stretched)."""
    from . import usp
    if name.startswith("grid:"):
        return 1 / GRID_ASPECT
    if not name.startswith(usp.PREFIX):
        return 1.0
    f = usp.image_path(name[len(usp.PREFIX):])
    if f is None:
        return 1.0
    sz = QImageReader(str(f)).size()
    return sz.height() / sz.width() if sz.isValid() and sz.width() > 0 else 1.0


def _place_pictograms(c: LabelContent, size: LabelSize, avail_h: float,
                      s_max: float) -> tuple[list[PlacedPictogram], float]:
    """Pictograms go in columns down the right edge; a captioned one has its caption just under it.
    Every pictogram is s wide; its height follows its own shape. Returns the placed pictograms
    and the width they take from the text."""
    names = c.pictograms
    n = len(names)
    aspects = [_aspect(name) for name in names]
    caps = [c.captions.get(name, "") for name in names]
    fits = [_caption_fit(cap, c.layout, s_max) if cap else None for cap in caps]
    extra = sum(f[1] for f in fits if f)
    s = min(s_max, (avail_h - extra - PICTO_GAP * (n - 1)) / sum(aspects))
    s = max(s, PICTO_MIN_MM)
    s = min(s, avail_h / max(aspects))  # a tall picture must still fit the label's height
    caps = [cap if cap and _caption_fit(cap, c.layout, s) else "" for cap in caps]
    # fill columns top to bottom
    columns: list[list[int]] = [[]]
    y = 0.0
    for i, name in enumerate(names):
        h = s * aspects[i] + (_caption_fit(caps[i], c.layout, s)[1] if caps[i] else 0.0)
        if columns[-1] and y + h > avail_h + 1e-6:
            columns.append([])
            y = 0.0
        columns[-1].append(i)
        y += h + PICTO_GAP
    cols = len(columns)
    x0 = size.width - MARGIN - cols * (s + PICTO_GAP) + PICTO_GAP
    out: list[PlacedPictogram] = []
    for col, idx in enumerate(columns):
        y = MARGIN
        x = x0 + col * (s + PICTO_GAP)
        for i in idx:
            rect = QRectF(x, y, s, s * aspects[i])
            y += rect.height()
            if caps[i]:
                pt, h = _caption_fit(caps[i], c.layout, s)  # type: ignore[misc]
                out.append(PlacedPictogram(names[i], rect, caps[i], QRectF(x - PICTO_GAP / 2, y, s + PICTO_GAP, h), pt))
                y += h
            else:
                out.append(PlacedPictogram(names[i], rect))
            y += PICTO_GAP
    return out, cols * (s + PICTO_GAP)


def _without_malay_indication(text: str) -> str:
    from .translate import MALAY_INDICATION
    marker = " · " + MALAY_INDICATION.split("{", 1)[0]
    return text.rsplit(marker, 1)[0] if marker in text else text


def _is_low_vision_second(c: LabelContent) -> bool:
    return c.layout is Layout.LOW_VISION and any(r == "dose" for r, _ in c.lines)


def layout_label(c: LabelContent, size: LabelSize, tag_style: str = "outline",
                 drop_repeat: bool = True) -> PlacedLabel:
    """Before a too-full label is refused: the dose grid is left off (it only repeats the dose
    line); then, on low vision label 2, the indication tag is left off (label 1 shows it big).
    Every line has already shrunk to its smallest size by then."""
    without_grid = replace(c, lines=[(r, t) for r, t in c.lines if r != GRID_ROLE])
    tries = [c]
    if without_grid.lines != c.lines:
        tries.append(without_grid)
    if drop_repeat and _is_low_vision_second(c) and any(r in TAG_ROLES for r, _ in c.lines):
        tries.append(replace(without_grid, lines=[(r, t) for r, t in without_grid.lines if r not in TAG_ROLES]))
    # last: the small Malay check line loses its "Untuk: ..." (the tag above still says what it's for)
    short = replace(tries[-1], lines=[(r, _without_malay_indication(t) if r == "instruction_ms" else t)
                                      for r, t in tries[-1].lines])
    if short.lines != tries[-1].lines:
        tries.append(short)
    for k, attempt in enumerate(tries):
        try:
            return replace(_layout(attempt, size), tag_style=tag_style)
        except DoesNotFit:
            if k == len(tries) - 1:
                raise
    raise AssertionError("unreachable")


def _layout(c: LabelContent, size: LabelSize) -> PlacedLabel:
    """Words come first: pictograms grow from their floor size up to PICTO_MM only while no
    key line (KEY_ROLES) gets smaller than it is with floor-size pictograms. Then the dose line
    and instructions grow into any room left over."""
    ensure_fonts()
    if not c.pictograms:
        return _layout_at(c, size, 0.0, grow=True)
    if c.picture_first and c.today is not None:
        pf = _layout_picture_first(c, size)
        if pf is not None:
            return pf
        return _layout(replace(c, picture_first=False, today=None), size)  # as big as today
    if c.picture_led:
        return _layout_picture_led(c, size)
    return _layout_words_first(c, size, PICTO_FLOOR_MM[c.layout], PICTO_MM[c.layout])


def _layout_picture_led(c: LabelContent, size: LabelSize) -> PlacedLabel:
    """LabelKita 2.0: the words-first sizing below, but with pictures from PICTO_LED_FLOOR_MM up to
    PICTO_LED_MM; the floor steps down to the usual PICTO_FLOOR_MM before the label is refused."""
    floor = PICTO_LED_FLOOR_MM[c.layout]
    while True:
        try:
            return _layout_words_first(c, size, floor, max(floor, PICTO_LED_MM[c.layout]))
        except DoesNotFit:
            if floor - PICTO_STEP_MM < PICTO_FLOOR_MM[c.layout] - 1e-9:
                raise
            floor -= PICTO_STEP_MM


def _layout_words_first(c: LabelContent, size: LabelSize, floor_mm: float, top_mm: float) -> PlacedLabel:
    base = _layout_at(c, size, floor_mm)
    best = None
    s = top_mm
    while s > floor_mm + 1e-9:
        try:
            big = _layout_at(c, size, s, [t.point_size for t in base.texts])
            # nor may the dose line or instructions break onto more lines than with floor pictograms
            if all(b.rect.height() <= f.rect.height() + 0.05 for b, f in zip(big.texts, base.texts)
                   if b.role in ("dose", "instruction")):
                best = _layout_at(c, size, s, [t.point_size for t in base.texts], grow=True)
                break
        except DoesNotFit:
            pass
        s -= PICTO_STEP_MM
    if best is None:
        best = _layout_at(c, size, floor_mm, grow=True)
        s = floor_mm
    # Bonus room: pictures may grow further (up to PICTO_BONUS_MM) only if every line of words,
    # small print included, stays exactly as big as it is now.
    pts = [t.point_size for t in best.texts]
    top = PICTO_BONUS_MM.get(c.layout, 0.0)
    if best.pictograms and abs(best.pictograms[0].rect.width() - s) < 1e-6:  # not held back by the label's height
        b = top
        while b > s + 1e-9:
            try:
                bonus = _layout_at(c, size, b, pts, grow=True)
                if all(abs(x.point_size - p) < 1e-9 for x, p in zip(bonus.texts, pts)):
                    return bonus
            except DoesNotFit:
                pass
            b -= PICTO_STEP_MM
    return best


def _n_lines(t: PlacedText) -> int:
    one = QFontMetricsF(make_font(t.point_size, t.bold), _device()).height() / (MEASURE_DPI / 25.4)
    h = t.rect.height() - (2 * TAG_INSET_Y if t.tag else 0.0)
    return max(1, round(h / one))


def _layout_picture_first(c: LabelContent, size: LabelSize) -> PlacedLabel | None:
    """Pictures first: the biggest pictures (PICTO_BONUS_MM_PF down to the floor) at which every
    line of words is still at least as big as on today's label and no line takes more lines than
    it does there (a clinic name never wraps). Then the dose line and instructions grow into
    what is left. None if no size works (the usual layout is used)."""
    try:
        ref = _layout(replace(c.today, today=None), size)
    except DoesNotFit:
        return None
    floor: dict[str, float] = {}
    lines_ref: dict[str, int] = {}
    for t in ref.texts:
        if t.role == GRID_ROLE:
            continue
        floor[t.role] = min(floor.get(t.role, 99.0), t.point_size)
        lines_ref[t.role] = max(lines_ref.get(t.role, 0), _n_lines(t))
    shown = [(r, t) for r, t in c.lines if t]
    roles = {r for r, _ in c.lines}
    styles = LOW_VISION_SECOND if c.layout is Layout.LOW_VISION and "dose" in roles else STYLES[c.layout]
    mins = [max(floor.get(r, styles[r].min_pt), styles[r].min_pt) if r != GRID_ROLE else styles[r].min_pt
            for r, _ in shown]
    s = PICTO_BONUS_MM_PF.get(c.layout, PICTO_MM_PF[c.layout])
    while s >= PICTO_FLOOR_MM[c.layout] - 1e-9:
        try:
            pl = _layout_at(c, size, s, mins, grow=True, all_roles=True)
            if (not ref.pictograms or pl.pictograms[0].rect.width() >= ref.pictograms[0].rect.width() - 1e-6) \
                    and all(_n_lines(t) <= lines_ref.get(t.role, 99) or t.role in ("dose", "instruction", "notes")
                   for t in pl.texts if t.role != GRID_ROLE) \
                    and all(t.point_size >= floor.get(t.role, 0) - 1e-9 for t in pl.texts if t.role != GRID_ROLE):
                return pl
        except DoesNotFit:
            pass
        s -= PICTO_STEP_MM
    return None


def _layout_at(c: LabelContent, size: LabelSize, picto_mm: float,
               min_pts: list[float] | None = None, grow: bool = False,
               all_roles: bool = False) -> PlacedLabel:
    """min_pts: no line may shrink below these sizes (DoesNotFit if it would).
    grow: then let the dose line and instructions use the room left over (GROW_PT)."""
    roles = {r for r, _ in c.lines}
    styles = LOW_VISION_SECOND if c.layout is Layout.LOW_VISION and "dose" in roles else STYLES[c.layout]
    lines = [(r, t) for r, t in c.lines if t]
    avail_h = size.height - 2 * MARGIN

    pics: list[PlacedPictogram] = []
    text_w = size.width - 2 * MARGIN
    if c.pictograms:
        pics, used_w = _place_pictograms(c, size, avail_h, picto_mm)
        text_w -= used_w

    text_w *= 0.98  # small safety margin; text is drawn in exactly the width it was measured in
    pts = [styles[r].pt for r, _ in lines]
    if all_roles and min_pts is not None:  # picture first: start no smaller than today's label
        pts = [max(p, m) for p, m in zip(pts, min_pts)]

    def shown():
        return [t if r == GRID_ROLE else _with_breaks(r, t, pt, styles[r].bold, text_w) for (r, t), pt in zip(lines, pts)]

    def height(r: str, t: str, pt: float) -> float:
        if r == GRID_ROLE:
            return min(pt, text_w / GRID_ASPECT)
        if r in TAG_ROLES:
            return _height_mm(t, pt, styles[r].bold, text_w - 2 * TAG_INSET_X) + 2 * TAG_INSET_Y
        return _height_mm(t, pt, styles[r].bold, text_w)

    def heights():
        return [height(r, t, pt) for (r, _), t, pt in zip(lines, shown(), pts)]

    hs = heights()
    while sum(hs) + GAP * (len(lines) - 1) > avail_h:
        shrunk = False
        for i, (r, _) in enumerate(lines):
            lowest = styles[r].min_pt if min_pts is None or (r not in KEY_ROLES and not all_roles) else min_pts[i]
            if pts[i] - STEP >= lowest - 1e-9:
                pts[i] -= STEP
                shrunk = True
        if not shrunk:
            worst = max(range(len(lines)), key=lambda i: hs[i])
            raise DoesNotFit(lines[worst][0])
        hs = heights()

    def fits(h: list[float]) -> bool:
        return sum(h) + GAP * (len(lines) - 1) <= avail_h

    caps = GROW_PT.get(c.layout, {}) if grow else {}
    growable = [i for i, (r, _) in enumerate(lines)
                if r in caps and pts[i] >= styles[r].pt - 1e-9]  # a line that had to shrink stays
    def n_lines(i: int) -> int:  # how many lines the text of line i takes at its current size
        r, t = lines[i][0], shown()[i]
        one = QFontMetricsF(make_font(pts[i], styles[r].bold), _device()).height() / (MEASURE_DPI / 25.4)
        return round(_height_mm(t, pts[i], styles[r].bold, text_w) / one)

    for role in ("dose", "instruction"):  # the dose line first, then the instructions
        for i in (k for k in growable if lines[k][0] == role):
            start = n_lines(i)
            while pts[i] + STEP <= caps[role] + 1e-9:
                pts[i] += STEP
                new = heights()
                if not fits(new) or n_lines(i) > start:  # bigger, but never broken onto more lines
                    pts[i] -= STEP
                    break
                hs = new

    placed: list[PlacedText] = []
    y = MARGIN
    spare = avail_h - (sum(hs) + GAP * (len(lines) - 1))
    for i, ((r, _), t, pt, h) in enumerate(zip(lines, shown(), pts, hs)):
        if r == "warning" and i == len(lines) - 1:
            y += spare  # warning sits at the bottom edge
        st = styles[r]
        placed.append(PlacedText(r, t, QRectF(MARGIN, y, text_w, h), pt, st.bold, st.center, r in TAG_ROLES))
        y += h + GAP
    return PlacedLabel(placed, pics, size, c.unverified)


def layout_labels(contents: list[LabelContent], size: LabelSize, tag_style: str = "outline") -> list[PlacedLabel]:
    """Lay out every label. On a low vision pair, if the how-to-take label (2) is too full,
    its notes move to label 1 (which has room) so the dose and instruction stay large."""
    out: list[PlacedLabel] = []
    i = 0
    while i < len(contents):
        c = contents[i]
        nxt = contents[i + 1] if i + 1 < len(contents) else None
        pair = (c.layout is Layout.LOW_VISION and nxt is not None and nxt.layout is Layout.LOW_VISION
                and not any(r == "dose" for r, _ in c.lines) and any(r == "dose" for r, _ in nxt.lines))
        if not pair:
            out.append(layout_label(c, size, tag_style))
            i += 1
            continue
        try:  # label 2 keeps its indication repeat unless moving the notes isn't enough
            out += [layout_label(c, size, tag_style), layout_label(nxt, size, tag_style, drop_repeat=False)]
        except DoesNotFit:
            notes = [(r, t) for r, t in nxt.lines if r == "notes"]
            if not notes:
                out += [layout_label(c, size, tag_style), layout_label(nxt, size, tag_style)]
                i += 2
                continue
            first = list(c.lines)
            at = next((k for k, (r, _) in enumerate(first) if r in ("instruction_ms", "quantity_date")), len(first))
            first[at:at] = notes
            second = [(r, t) for r, t in nxt.lines if r != "notes"]
            try:
                out += [layout_label(replace(c, lines=first), size, tag_style),
                        layout_label(replace(nxt, lines=second), size, tag_style)]
            except DoesNotFit:  # label 1 has no room for the notes: keep them, drop label 2's repeat
                out += [layout_label(c, size, tag_style), layout_label(nxt, size, tag_style)]
        i += 2
    return out

