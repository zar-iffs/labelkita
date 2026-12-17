"""Contribute: add a word or a pictogram, and export contributions for the phrase list keeper."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QScrollArea, QWidget, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout)

from ..model import PhraseEntry
from ..paths import user_dir
from ..phrases import PhraseTable, template_problem
from .icons import icon
from .screenfit import resize_within_screen


def contrib_pictogram_dir() -> Path:
    d = user_dir() / "contrib" / "pictograms"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _in_main_list(svg: Path) -> bool:
    """True if the main list (shipped or downloaded by an update) already has this exact pictogram."""
    from ..render import PICTOGRAM_DIR
    for d in (user_dir() / "data" / "pictograms", PICTOGRAM_DIR):
        f = d / svg.name
        if f.exists() and f.read_bytes() == svg.read_bytes():
            return True
    return False


class _Status(QLabel):
    def setText(self, text):  # noqa: N802 - show only when there is something to say
        super().setText(text)
        self.setVisible(bool(text))


class ContributeDialog(QDialog):
    # short names in the box (a long one would be cut off); the example shows on its own line below it
    KINDS = [("phrase", "Instruction or note"), ("indication", "What it's for"), ("route", "Where it goes"),
             ("verb", "Action"), ("unit", "Unit"), ("warning", "Warning"), ("usp_words", "Words for USP mode")]
    KIND_HINTS = {"phrase": "e.g. Sila ambil ubat SELEPAS makan", "indication": "e.g. Kencing manis",
                  "route": "e.g. Dibawah Kulit", "verb": "e.g. Ambil, Suntik, Titis", "unit": "e.g. biji, supp",
                  "warning": "e.g. UBAT TERKAWAL JAUHI DARIPADA KANAK-KANAK",
                  "usp_words": "Wording printed where USP has no pictogram, e.g. Suntik 30 minit SEBELUM makan"}

    def __init__(self, table: PhraseTable, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Contribute")
        resize_within_screen(self, 560, 640)
        self._table = table
        outer = QVBoxLayout(self); outer.setSpacing(10); outer.setContentsMargins(24, 20, 24, 20)
        # the form scrolls on short screens; status and the bottom buttons always stay in view
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setObjectName("DialogScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget(); host.setObjectName("DialogHost")
        v = QVBoxLayout(host); v.setSpacing(10); v.setContentsMargins(0, 0, 8, 0)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)
        h = QLabel("Contribute"); h.setObjectName("DialogHeading"); v.addWidget(h)
        intro = QLabel("Add wording the app doesn't know yet, or a new pictogram. Your additions work on this "
                       "computer straight away and are marked 'not yet verified'. Export them and send the file "
                       "to the phrase list keeper so everyone gets them. Never enter patient details.")
        intro.setWordWrap(True); intro.setObjectName("Muted"); v.addWidget(intro)

        word = QLabel("Add a word or phrase"); word.setObjectName("DialogSub"); v.addWidget(word)
        f = QFormLayout(); f.setSpacing(8)
        self.kind_box = QComboBox()
        # let the box shrink on narrow screens instead of pushing the form off the edge
        self.kind_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.kind_box.setMinimumContentsLength(16)
        for k, label in self.KINDS:
            self.kind_box.addItem(label, k)
        self.kind_hint = QLabel(""); self.kind_hint.setObjectName("Muted"); self.kind_hint.setWordWrap(True)
        self.kind_box.currentIndexChanged.connect(
            lambda _: self.kind_hint.setText(self.KIND_HINTS.get(self.kind_box.currentData(), "")))
        self.kind_hint.setText(self.KIND_HINTS[self.KINDS[0][0]])
        self.key_edit = QLineEdit(); self.key_edit.setPlaceholderText("Malay, exactly as printed by MyPhIS")
        self.zh_edit, self.ta_edit, self.sem_edit = QLineEdit(), QLineEdit(), QLineEdit()
        self.plain_edit = QLineEdit(); self.plain_edit.setPlaceholderText("Optional: short plain Malay")
        self.picto_edit = QLineEdit(); self.picto_edit.setPlaceholderText("Optional, e.g. after_food, night")
        self.name_edit = QLineEdit()
        for label, w in (("Type", self.kind_box), ("Malay (MyPhIS)", self.key_edit), ("Chinese", self.zh_edit),
                         ("Tamil", self.ta_edit), ("Semai", self.sem_edit), ("Plain Malay", self.plain_edit),
                         ("Pictograms", self.picto_edit), ("Your name", self.name_edit)):
            f.addRow(label, w)
            if w is self.kind_box:
                f.addRow("", self.kind_hint)
            if isinstance(w, QLineEdit):
                w.textChanged.connect(self._validate)
        v.addLayout(f)
        self.save_word_button = QPushButton("  Save word"); self.save_word_button.setIcon(icon("check", "#FFFFFF"))
        self.save_word_button.setObjectName("PrimarySmall")
        self.save_word_button.clicked.connect(self.save_word)
        v.addWidget(self.save_word_button)

        pic = QLabel("Add a pictogram"); pic.setObjectName("DialogSub"); v.addWidget(pic)
        row = QHBoxLayout()
        hint = QLabel("SVG image, simple black lines on white works best on labels.")
        hint.setObjectName("Muted"); hint.setWordWrap(True)
        add_pic = QPushButton("  Choose SVG…"); add_pic.setIcon(icon("image"))
        add_pic.clicked.connect(self._choose_pictogram)
        row.addWidget(hint, 1); row.addWidget(add_pic)
        v.addLayout(row)

        v.addStretch()
        v = outer
        self.status = _Status(""); self.status.setObjectName("Status"); self.status.setWordWrap(True)
        self.status.hide()
        self.status.setProperty("kind", "ok")
        v.addWidget(self.status)
        bottom = QHBoxLayout()
        exp = QPushButton("  Export my contributions…"); exp.setIcon(icon("export"))
        exp.clicked.connect(lambda: self.export())
        close = QPushButton("Close"); close.clicked.connect(self.accept)
        bottom.addWidget(exp); bottom.addStretch(); bottom.addWidget(close)
        v.addLayout(bottom)
        self._validate()

    def _validate(self) -> None:
        ok = bool(self.key_edit.text().strip() and self.name_edit.text().strip()
                  and any(e.text().strip() for e in (self.zh_edit, self.ta_edit, self.sem_edit, self.plain_edit)))
        self.save_word_button.setEnabled(ok)

    def save_word(self) -> None:
        kind, key = self.kind_box.currentData(), " ".join(self.key_edit.text().split())
        base = self._table.lookup(kind, key)
        vals = {"zh": self.zh_edit.text().strip(), "ta": self.ta_edit.text().strip(),
                "sem": self.sem_edit.text().strip(), "plain_ms": self.plain_edit.text().strip()}
        if kind == "template" and any(template_problem(key, x) for x in vals.values()):
            self.status.setText("The sentence pattern is missing a placeholder.")
            return
        keep = lambda new, old: new or old  # noqa: E731  - don't wipe other languages
        e = PhraseEntry(key=key, kind=kind,
                        zh=keep(vals["zh"], base.zh if base else ""), ta=keep(vals["ta"], base.ta if base else ""),
                        sem=keep(vals["sem"], base.sem if base else ""),
                        plain_ms=keep(vals["plain_ms"], base.plain_ms if base else ""),
                        pictograms=[p.strip() for p in re.split(r"[,;]", self.picto_edit.text()) if p.strip()]
                        or (base.pictograms if base else []),
                        added_by=self.name_edit.text().strip(), verified_by="", source="local")
        self._table.add_local(e)
        self.status.setText(f"Saved '{key}'. It works on this computer now and is marked not yet verified.")
        for w in (self.key_edit, self.zh_edit, self.ta_edit, self.sem_edit, self.plain_edit, self.picto_edit):
            w.clear()

    def _choose_pictogram(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose a pictogram", "", "SVG images (*.svg)")
        if path:
            self.add_pictogram(Path(path))

    def add_pictogram(self, path: Path) -> str | None:
        if not QSvgRenderer(str(path)).isValid():
            self.status.setText(f"{path.name} is not a valid SVG image.")
            return None
        name = re.sub(r"[^a-z0-9]+", "_", path.stem.lower()).strip("_") or "pictogram"
        (contrib_pictogram_dir() / f"{name}.svg").write_bytes(Path(path).read_bytes())
        self.status.setText(f"Added pictogram '{name}'. Use this name in the Pictograms box of a word.")
        return name

    def export(self, dest: Path | None = None) -> None:
        if dest is None:
            path, _ = QFileDialog.getSaveFileName(self, "Export my contributions", "my-contributions.zip",
                                                  "Zip files (*.zip)")
            if not path:
                return
            dest = Path(path)
        tmp_csv = user_dir() / "export_tmp.csv"
        n = self._table.export_local(tmp_csv)
        pics = [p for p in sorted(contrib_pictogram_dir().glob("*.svg")) if not _in_main_list(p)]
        if n == 0 and not pics:
            tmp_csv.unlink(missing_ok=True)
            self.status.setText("Nothing to export: every word and pictogram you added is already in the main list.")
            return
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(tmp_csv, "local_phrases.csv")
            for p in pics:
                z.write(p, f"pictograms/{p.name}")
        tmp_csv.unlink(missing_ok=True)
        self.status.setText(f"Exported {n} word(s) and {len(pics)} pictogram(s) to {dest.name}. "
                            "Send this file to the phrase list keeper.")
