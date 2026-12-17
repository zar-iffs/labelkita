"""A dialog whose body scrolls and whose Close button always stays in view, sized to fit the screen."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from labelkita.gui.screenfit import resize_within_screen

from .widgets import label


class ScrollDialog(QDialog):
    def __init__(self, title: str, heading: str, width: int, height: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        outer = QVBoxLayout(self); outer.setContentsMargins(26, 22, 26, 20); outer.setSpacing(12)
        h = label(heading, "DialogHeading")
        outer.addWidget(h)
        sa = QScrollArea(); sa.setObjectName("DialogScroll"); sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget(); host.setObjectName("DialogHost")
        self.body = QVBoxLayout(host); self.body.setContentsMargins(0, 0, 10, 0); self.body.setSpacing(0)
        sa.setWidget(host)
        outer.addWidget(sa, 1)
        row = QHBoxLayout(); row.addStretch(1)
        self.close_button = QPushButton("Close"); self.close_button.setDefault(True)
        self.close_button.clicked.connect(self.accept)
        row.addWidget(self.close_button)
        outer.addLayout(row)
        resize_within_screen(self, width, height)

    def rule(self) -> None:
        r = QFrame(); r.setObjectName("K2Rule")
        self.body.addWidget(r)
