"""Ask the pharmacist for translations the phrase table doesn't have yet."""
from __future__ import annotations

from dataclasses import asdict

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QFrame, QGridLayout, QGroupBox, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ..model import Language, PhraseEntry
from ..phrases import PhraseTable, template_problem
from .screenfit import resize_within_screen

KIND_NAMES = {"unit": "Unit", "phrase": "Instruction", "verb": "Action", "route": "Where it goes", "indication": "Indication", "warning": "Warning",
              "template": "Sentence pattern"}
LANG_NAMES = {Language.CHINESE: "Chinese", Language.TAMIL: "Tamil", Language.SEMAI: "Semai",
              Language.MALAY: "Malay"}
_FIELD = {Language.CHINESE: "zh", Language.TAMIL: "ta", Language.SEMAI: "sem", Language.MALAY: "plain_ms"}


class UnknownPhrasesDialog(QDialog):
    malay_requested = Signal(list)  # MyPhIS indications to print in Malay for now

    def __init__(self, missing: list[tuple[str, str, Language]], table: PhraseTable, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New wording needs a translation")
        self._missing = missing
        self._table = table
        lay = QVBoxLayout(self)
        langs = sorted({LANG_NAMES[l] for _, _, l in missing})
        intro = QLabel(
            f"These words from the MyPhIS label are not in the phrase list yet for {', '.join(langs)}.\n"
            "Only fill this in if you speak the language. Your entry is used straight away and is marked "
            "'not yet verified' until a verifier checks it.\n"
            "Never type patient names, IC numbers or other personal details here.")
        intro.setWordWrap(True)  # wraps on small screens instead of widening the dialog past the edge
        intro.setMinimumWidth(420)
        box = QGroupBox("Translations")
        grid = QGridLayout(box)
        for col, h in enumerate(["Type", "Malay (from MyPhIS)", "Translation", "Pictograms (optional)"]):
            grid.addWidget(QLabel(f"<b>{h}</b>"), 0, col)
        self._edits: list[tuple[QLineEdit, QLineEdit]] = []
        for row, (kind, key, lang) in enumerate(missing, start=1):
            grid.addWidget(QLabel(KIND_NAMES.get(kind, kind)), row, 0)
            key_label = QLabel(key); key_label.setWordWrap(True); key_label.setMinimumWidth(140)
            grid.addWidget(key_label, row, 1)
            tr, pics = QLineEdit(), QLineEdit()
            if kind == "template":
                tr.setPlaceholderText("use {dose} {unit} {tpd}" if "dose" in key else "use {x}")
                tr.setMinimumWidth(tr.fontMetrics().horizontalAdvance(tr.placeholderText()) + 30)
            existing = table.lookup(kind, key)
            if existing:
                pics.setText(", ".join(existing.pictograms))
            tr.textChanged.connect(self._validate)
            grid.addWidget(tr, row, 2)
            grid.addWidget(pics, row, 3)
            self._edits.append((tr, pics))
        # a PDF can have many new words: the list scrolls, so the name box and Save always stay on screen
        scroll = QScrollArea(); scroll.setObjectName("DialogScroll"); scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        # on a very narrow screen the table scrolls sideways rather than being cut off
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        host = QWidget(); host.setObjectName("DialogHost")
        hv = QVBoxLayout(host); hv.setContentsMargins(0, 0, 8, 0)
        # the intro scrolls with the list: on a short screen a fixed intro would be squeezed and cut off
        hv.addWidget(intro); hv.addWidget(box); hv.addStretch()
        scroll.setWidget(host)
        self._scroll = scroll
        lay.addWidget(scroll, 1)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.textChanged.connect(self._validate)
        form.addRow("Your name", self.name_edit)
        lay.addLayout(form)
        self.problem = QLabel("")
        self.problem.setStyleSheet("color:#b00000;")
        self.problem.setWordWrap(True)
        lay.addWidget(self.problem)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Save)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        # an indication without a translation can still print, in MyPhIS's Malay words, this time only
        self.malay_button = self.buttons.addButton("Print Malay for now", QDialogButtonBox.ButtonRole.ActionRole)
        self.malay_button.setToolTip("Prints what the medicine is for in Malay (MyPhIS's own words) on this "
                                     "PDF's labels. The label is marked 'not yet verified'.")
        self.malay_button.clicked.connect(self._print_malay)
        self.malay_button.setVisible(bool(self.indications()))
        lay.addWidget(self.buttons)
        self._validate()
        host.adjustSize()
        need = self.sizeHint().height() - scroll.sizeHint().height() + host.sizeHint().height() + 4
        resize_within_screen(self, 780, need)

    def indications(self) -> list[str]:
        return [key for kind, key, _ in self._missing if kind == "indication"]

    def _print_malay(self) -> None:
        keys = self.indications()
        self.done(2)  # neither Save (1) nor Cancel (0)
        self.malay_requested.emit(keys)

    def items(self) -> list[tuple[str, str]]:
        return [(k, key) for k, key, _ in self._missing]

    def set_translation(self, i: int, text: str) -> None:
        self._edits[i][0].setText(text)

    def _validate(self) -> None:
        problems = []
        for (kind, key, _), (tr, _) in zip(self._missing, self._edits):
            if kind == "template" and tr.text().strip():
                p = template_problem(key, tr.text().strip())
                if p:
                    problems.append(f"The sentence pattern {p}.")
        ok = (bool(self.name_edit.text().strip()) and all(t.text().strip() for t, _ in self._edits)
              and not problems)
        if hasattr(self, "problem"):
            self.problem.setText(" ".join(problems))
        self.ok_button.setEnabled(ok)

    def entries(self) -> list[PhraseEntry]:
        out = []
        for (kind, key, lang), (tr, pics) in zip(self._missing, self._edits):
            base = self._table.lookup(kind, key) or PhraseEntry(key=key, kind=kind)
            d = asdict(base)
            d[_FIELD[lang]] = tr.text().strip()
            d["pictograms"] = [p.strip() for p in pics.text().replace(";", ",").split(",") if p.strip()]
            d["added_by"] = self.name_edit.text().strip()
            d["verified_by"] = ""
            d["source"] = "local"
            out.append(PhraseEntry(**d))
        return out
