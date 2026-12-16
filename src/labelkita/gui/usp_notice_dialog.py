"""Import USP pictograms: the licence notice and the steps to get the GIF zip from USP.

A QMessageBox can't scroll and picks its own width, so on a small laptop with large Windows scaling it
ran off the bottom of the screen (buttons hidden) and broke the USP address mid-word. This dialog keeps
the text in a scroll area and the buttons always in view, inside the screen it opens on.
"""
from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from . import theme
from .screenfit import resize_within_screen

WIDTH = 560


class UspNoticeDialog(QDialog):
    def __init__(self, text: str, url: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import USP pictograms")
        self._text = text
        outer = QVBoxLayout(self); outer.setContentsMargins(24, 20, 24, 20); outer.setSpacing(14)
        scroll = QScrollArea(); scroll.setObjectName("DialogScroll"); scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget(); host.setObjectName("DialogHost")
        v = QVBoxLayout(host); v.setContentsMargins(0, 0, 8, 0); v.setSpacing(10)
        heading = QLabel("Import USP pictograms"); heading.setObjectName("DialogHeading")
        heading.setWordWrap(True)
        v.addWidget(heading)
        # the address gets its own line and may break only at its slashes, never mid-word
        body = html.escape(text).replace("\n", "<br>")
        link = html.escape(url)
        shown = link.replace("/", "/&#8203;")  # zero-width space: a line may break after a slash
        color = theme.colors()["ACCENT_LINK"]  # readable on both skins
        body = body.replace(link, f'<a href="{link}" style="color:{color}">{shown}</a>')
        self.body = QLabel(body); self.body.setTextFormat(Qt.TextFormat.RichText)
        self.body.setWordWrap(True); self.body.setOpenExternalLinks(True)
        self.body.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)  # copy or click
        v.addWidget(self.body)
        v.addStretch()
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)

        row = QHBoxLayout(); row.addStretch()
        self.accept_button = QPushButton("I accept, choose the zip"); self.accept_button.setObjectName("PrimarySmall")
        self.accept_button.clicked.connect(self.accept)
        self.cancel_button = QPushButton("Cancel"); self.cancel_button.clicked.connect(self.reject)
        row.addWidget(self.accept_button); row.addWidget(self.cancel_button)
        outer.addLayout(row)
        self.accept_button.setDefault(True)
        self._clicked = None
        self.accepted.connect(lambda: setattr(self, "_clicked", self.accept_button))
        self.rejected.connect(lambda: setattr(self, "_clicked", self.cancel_button))

        # as tall as the text needs, but never past the screen; beyond that the text scrolls
        inner_w = WIDTH - 48 - 8
        need = 20 + heading.heightForWidth(inner_w) + 10 + self.body.heightForWidth(inner_w) + 14 \
            + self.accept_button.sizeHint().height() + 20 + 8
        resize_within_screen(self, WIDTH, need)

    def text(self) -> str:
        return self._text

    def clickedButton(self):
        return self._clicked
