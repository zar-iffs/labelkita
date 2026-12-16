"""Draw placed labels to an in-memory PDF, a preview image, or a printer.

Nothing is written to disk: label PDFs are built in a QBuffer.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMarginsF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPainterPath, QPdfWriter, QPen
from PySide6.QtSvg import QSvgRenderer

from .dose_grid import ASPECT as GRID_ASPECT, ROLE as GRID_ROLE, grid_svg
from .layout import (MEASURE_DPI, TAG_FRAME, TAG_INSET_Y, TAG_PAD_X, TAG_PAD_Y, TAG_RADIUS, LabelSize, PlacedLabel,
                     PlacedText, ensure_fonts, make_font, tag_inner, text_flags)

PICTOGRAM_DIR = Path(__file__).parent / "data" / "pictograms"


def pictogram_path(name: str) -> Path | None:
    """Pictograms from a downloaded update win over the ones shipped with the app.
    "usp:NN" names the imported USP pictogram NN (see usp.py)."""
    from .paths import user_dir
    from . import usp
    if name.startswith(usp.PREFIX):
        return usp.image_path(name[len(usp.PREFIX):])
    for d in (user_dir() / "data" / "pictograms", user_dir() / "contrib" / "pictograms", PICTOGRAM_DIR):
        f = d / f"{name}.svg"
        if f.exists():
            return f
    return None
PDF_DPI = 600


def _page_size(size: LabelSize) -> QPageSize:
    return QPageSize(QSizeF(size.width, size.height), QPageSize.Unit.Millimeter, "",
                     QPageSize.SizeMatchPolicy.ExactMatch)


_K = MEASURE_DPI / 25.4  # grid pixels per mm


def _grid(r: QRectF) -> QRectF:
    return QRectF(r.x() * _K, r.y() * _K, r.width() * _K, r.height() * _K)


def _paint(p: QPainter, label: PlacedLabel, dpi: float) -> None:
    p.save()
    p.scale(dpi / MEASURE_DPI, dpi / MEASURE_DPI)  # draw on the 600 dpi grid the layout measured on
    p.setPen(QColor("black"))
    for t in label.texts:
        if t.role == GRID_ROLE:
            r = t.rect
            QSvgRenderer(grid_svg(t.text)).render(p, _grid(QRectF(r.x(), r.y(), r.height() * GRID_ASPECT, r.height())))
            continue
        if t.tag:
            _draw_tag(p, t, label.tag_style)
            continue
        p.setFont(make_font(t.point_size, t.bold))
        p.drawText(_grid(t.rect), text_flags(t.center), t.text)
    for pic in label.pictograms:
        if pic.name.startswith("grid:"):  # the dose grid, drawn as a picture
            QSvgRenderer(grid_svg(pic.name[len("grid:"):])).render(p, _grid(pic.rect))
            continue
        f = pictogram_path(pic.name)
        if f is not None and f.suffix.lower() == ".svg":
            QSvgRenderer(str(f)).render(p, _grid(pic.rect))
        elif f is not None:
            _draw_image(p, QImage(str(f)), _grid(pic.rect))
        if pic.caption and pic.caption_rect is not None:
            p.setFont(make_font(pic.caption_pt, True))
            p.drawText(_grid(pic.caption_rect), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop),
                       pic.caption)
    p.restore()


def _draw_tag(p: QPainter, t: PlacedText, style: str) -> None:
    """The indication tag: a rounded box that hugs the words, set inside the room the layout
    kept for it. "outline": black words in a black frame (prints well on any label printer);
    "black": white words on a black box."""
    p.save()
    font = make_font(t.point_size, t.bold)
    p.setFont(font)
    inner = _grid(tag_inner(t.rect))
    words = p.boundingRect(inner, text_flags(t.center), t.text)
    pad_x, pad_y, frame = (TAG_PAD_X + TAG_FRAME) * _K, (TAG_PAD_Y + TAG_FRAME) * _K, TAG_FRAME * _K
    outer = QRectF(inner.x() - pad_x, inner.y() - pad_y,
                   min(words.width(), inner.width()) + 2 * pad_x, inner.height() + 2 * pad_y)
    path = QPainterPath()
    radius = TAG_RADIUS * _K
    if style == "black":
        path.addRoundedRect(outer, radius, radius)
        p.fillPath(path, QColor("black"))
        p.setPen(QColor("white"))
    else:
        path.addRoundedRect(outer.adjusted(frame / 2, frame / 2, -frame / 2, -frame / 2), radius, radius)
        p.strokePath(path, QPen(QColor("black"), frame))
        p.setPen(QColor("black"))
    p.drawText(inner, text_flags(t.center), t.text)
    p.restore()


def _draw_image(p: QPainter, img: QImage, box: QRectF) -> None:
    """Draw a picture whole and unchanged in shape: scaled to fit the box, centred, never cropped
    or stretched (USP pictograms must keep their caption and copyright mark)."""
    if img.isNull():
        return
    k = min(box.width() / img.width(), box.height() / img.height())
    w, h = img.width() * k, img.height() * k
    target = QRectF(box.x() + (box.width() - w) / 2, box.y() + (box.height() - h) / 2, w, h)
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    p.drawImage(target, img)
    p.restore()


def needed_height_mm(t: PlacedText, dpi: float) -> float:
    """Height the text actually takes when painted on a device of this resolution."""
    img = QImage(8, 8, QImage.Format.Format_RGB32)
    dpm = round(dpi / 0.0254)
    img.setDotsPerMeterX(dpm)
    img.setDotsPerMeterY(dpm)
    p = QPainter(img)
    p.scale(dpi / MEASURE_DPI, dpi / MEASURE_DPI)
    p.setFont(make_font(t.point_size, t.bold))
    box = _grid(tag_inner(t.rect) if t.tag else t.rect)
    r = p.boundingRect(QRectF(box.x(), box.y(), box.width(), 1e6), text_flags(t.center), t.text)
    p.end()
    return r.height() / _K + (2 * TAG_INSET_Y if t.tag else 0.0)


def render_pdf_bytes(placed: list[PlacedLabel], size: LabelSize) -> bytes:
    ensure_fonts()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    w = QPdfWriter(buf)
    w.setResolution(PDF_DPI)
    w.setPageLayout(QPageLayout(_page_size(size), QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))
    w.setCreator("LabelKita")
    p = QPainter(w)
    for i, label in enumerate(placed):
        if i:
            w.newPage()
        _paint(p, label, PDF_DPI)
    p.end()
    buf.close()
    return bytes(data.data())


def render_preview(placed: PlacedLabel, dpi: int) -> QImage:
    ensure_fonts()
    k = dpi / 25.4
    img = QImage(round(placed.size.width * k), round(placed.size.height * k), QImage.Format.Format_RGB32)
    dpm = round(dpi / 0.0254)
    img.setDotsPerMeterX(dpm)
    img.setDotsPerMeterY(dpm)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    _paint(p, placed, dpi)
    p.end()
    return img


def print_labels(placed: list[PlacedLabel], printer) -> None:
    """Print each label on its own page of the label stock. `printer` is a QPrinter."""
    ensure_fonts()
    size = placed[0].size
    printer.setPageLayout(QPageLayout(_page_size(size), QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))
    printer.setFullPage(True)
    p = QPainter(printer)
    for i, label in enumerate(placed):
        if i:
            printer.newPage()
        _paint(p, label, printer.resolution())
    p.end()
