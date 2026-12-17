"""Settings: label size, indication tag, USP pictograms, appearance. Changes apply at once."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from labelkita import usp
from labelkita.layout import LabelSize

from ..settings import Settings
from .dialog_base import ScrollDialog
from .widgets import label, link


def segmented(options: list[tuple[str, object]], current, on_pick) -> QWidget:
    box = QWidget(); box.setObjectName("Segmented")
    h = QHBoxLayout(box); h.setContentsMargins(3, 3, 3, 3); h.setSpacing(2)
    group = QButtonGroup(box); group.setExclusive(True)
    box.buttons = {}
    for text, value in options:
        b = QPushButton(text); b.setObjectName("Segment"); b.setCheckable(True)
        b.setChecked(value == current)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda _=False, v=value: on_pick(v))
        group.addButton(b); h.addWidget(b)
        box.buttons[value] = b
    box.group = group
    return box


class SettingsDialog(ScrollDialog):
    def __init__(self, settings: Settings, import_usp, on_change, parent=None):
        super().__init__("Settings", "Settings", 560, 540, parent)
        self.settings, self._import, self._changed = settings, import_usp, on_change
        self.size_box = segmented([("9 × 6 cm", LabelSize.STANDARD_90x60), ("8 × 6 cm", LabelSize.FISICIEN_80x60)],
                                  settings.label_size, self._set_size)
        self.tag_box = segmented([("Outline", "outline"), ("Black", "black")], settings.tag_style, self._set_tag)
        self.skin_box = segmented([("Light", "glass"), ("Dark", "dark")], settings.skin, self._set_skin)
        self.usp_note = label("", "K2RowNote")
        again = link("Import again…"); again.clicked.connect(self._reimport)
        self.printer_note = label("", "K2RowNote")
        rows = [("Label size", label("8 × 6 cm for FiSiCien printers", "K2RowNote"), self.size_box),
                ("Printer", self.printer_note, None),
                ("Indication tag", label("Black needs a printer that prints solid black", "K2RowNote"), self.tag_box),
                ("USP pictograms", self.usp_note, again),
                ("Appearance", label("Never changes the printed labels", "K2RowNote"), self.skin_box)]
        for i, (name, note, control) in enumerate(rows):
            if i:
                self.rule()
            row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 12, 0, 12); h.setSpacing(16)
            v = QVBoxLayout(); v.setSpacing(2)
            v.addWidget(label(name, "K2RowName")); v.addWidget(note)
            h.addLayout(v, 1)
            if control is not None:
                h.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
            self.body.addWidget(row)
        self.body.addStretch(1)
        self._refresh()

    def _refresh(self) -> None:
        n = sum(1 for _ in usp.usp_dir().glob("*.GIF")) if usp.usp_dir().exists() else 0
        self.usp_note.setText(f"{n} pictures on this computer" if n else "Not imported yet")
        p = self.settings.printer
        self.printer_note.setText(f"{p}. You can pick another each time you print." if p
                                  else "You pick it the first time you print; it is remembered.")

    def _set_size(self, v) -> None:
        self.settings.label_size = v; self._changed()

    def _set_tag(self, v) -> None:
        self.settings.tag_style = v; self._changed()

    def _set_skin(self, v) -> None:
        self.settings.skin = v; self._changed()

    def _reimport(self) -> None:
        self._import()
        self._refresh()
