"""Building blocks of the LabelKita 2.0 window."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QCheckBox, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from labelkita.gui import theme
from .icons import icon
from labelkita.render import render_preview

PREVIEW_RENDER_DPI = 300
FLAG_TEXT = "“{w}” has no USP picture. Explain it at the counter."
LABEL_NAMES = ("Label 1 · What it is", "Label 2 · How to take it")


def label(text: str, name: str, wrap: bool = True) -> QLabel:
    w = QLabel(text)
    w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def link(text: str, quiet: bool = False) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("K2QuietLink" if quiet else "K2Link")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFlat(True)
    return b


def icon_button(name: str, tip: str) -> QPushButton:
    b = QPushButton()
    b.setObjectName("K2Icon")
    b.setIcon(icon(name, theme.colors()["MUTED"], 18))
    b.setIconSize(QSize(18, 18))
    b.setFixedSize(38, 38)
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.icon_name = name
    return b


def shadow(w: QWidget, blur: int = 26, dy: int = 6) -> None:
    s = QGraphicsDropShadowEffect(w)
    s.setBlurRadius(blur); s.setOffset(0, dy)
    s.setColor(QColor(*map(int, theme.colors()["CARD_SHADOW"].split(","))))
    w.setGraphicsEffect(s)


class ClickFrame(QFrame):
    clicked = Signal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)


def step_row(num: int, title: str, text: str) -> QWidget:
    row = QWidget()
    h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(14)
    n = label(str(num), "K2StepNum", wrap=False)
    n.setFixedSize(28, 28); n.setAlignment(Qt.AlignmentFlag.AlignCenter)
    h.addWidget(n, 0, Qt.AlignmentFlag.AlignTop)
    v = QVBoxLayout(); v.setSpacing(2)
    v.addWidget(label(title, "K2StepTitle"))
    v.addWidget(label(text, "K2StepText"))
    h.addLayout(v, 1)
    return row


class LabelPreview(QWidget):
    """One label: its tick box and its picture, drawn sharp once and scaled to the width it gets."""
    toggled = Signal()

    def __init__(self, placed, title: str):
        super().__init__()
        self.placed = placed
        self._image = render_preview(placed, PREVIEW_RENDER_DPI)
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(6)
        self.tick = QCheckBox(title)
        self.tick.setObjectName("Tick")
        self.tick.setChecked(True)
        self.tick.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tick.toggled.connect(lambda _=False: self.toggled.emit())
        v.addWidget(self.tick)
        self.picture = QLabel()
        self.picture.setStyleSheet("background: white; border-radius: 4px;")
        self.picture.setCursor(Qt.CursorShape.PointingHandCursor)
        self.picture.mousePressEvent = lambda e: self.tick.toggle()
        shadow(self.picture, 18, 3)
        v.addWidget(self.picture)
        self._w = 0

    def set_width(self, width: int) -> None:
        width = max(120, width)
        if width == self._w:
            return
        self._w = width
        dpr = self.devicePixelRatioF() or 1.0
        img = self._image.scaledToWidth(round(width * dpr), Qt.TransformationMode.SmoothTransformation)
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(dpr)
        self.picture.setPixmap(pm)
        self.picture.setFixedSize(round(pm.width() / dpr), round(pm.height() / dpr))


class MedicineCard(QFrame):
    """One medicine: its number and name, its two labels side by side, and the no-picture note."""
    toggled = Signal()

    def __init__(self, medicine):
        super().__init__()
        self.setObjectName("K2Medicine")
        self.medicine = medicine
        v = QVBoxLayout(self); v.setContentsMargins(16, 12, 16, 14); v.setSpacing(8)
        top = QHBoxLayout(); top.setSpacing(10)
        num = label(str(medicine.number), "K2Num", wrap=False)
        num.setFixedSize(24, 24); num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(num, 0, Qt.AlignmentFlag.AlignTop)
        top.addWidget(label(medicine.drug, "K2Drug"), 1)
        v.addLayout(top)
        self._pair = QGridLayout(); self._pair.setHorizontalSpacing(12); self._pair.setVerticalSpacing(10)
        self.previews = [LabelPreview(p, LABEL_NAMES[i] if i < 2 else f"Label {i + 1}")
                         for i, p in enumerate(medicine.labels)]
        for i, p in enumerate(self.previews):
            p.toggled.connect(self.toggled.emit)
            self._pair.addWidget(p, 0, i, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        v.addLayout(self._pair)
        self.flags = []
        for w in medicine.no_picture:
            f = label(FLAG_TEXT.format(w=w), "NoPictureFlag")
            self.flags.append(f)
            v.addWidget(f)
        if getattr(medicine, "dose_not_chinese", False):
            f = label("Dose line kept in Malay: not in the Chinese set. Explain it at the counter.", "NoPictureFlag")
            self.flags.append(f)
            v.addWidget(f)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

    def set_width(self, width: int) -> None:
        """Lay the card out `width` points wide: labels side by side, or one above the other if narrow."""
        inner = width - 32
        side = (inner - 12) // 2
        stacked = side < 200
        for i, p in enumerate(self.previews):
            self._pair.removeWidget(p)
            self._pair.addWidget(p, i if stacked else 0, 0 if stacked else i,
                                 Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            p.set_width(inner if stacked else side)
