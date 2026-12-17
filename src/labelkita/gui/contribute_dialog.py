"""Contribute: add a word or a pictogram, and export contributions for the phrase list keeper."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QMessageBox, QProgressDialog, QScrollArea, QWidget,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout)

from ..model import PhraseEntry
from ..paths import user_dir
from ..phrases import PhraseTable, template_problem
from .. import suggest
from .icons import icon
from .screenfit import resize_within_screen


def contrib_pictogram_dir() -> Path:
    d = user_dir() / "contrib" / "pictograms"
    d.mkdir(parents=True, exist_ok=True)
    return d


class _Status(QLabel):
    def setText(self, text):  # noqa: N802 - show only when there is something to say
        super().setText(text)
        self.setVisible(bool(text))


class _Relay(QObject):
    """Carries results from a worker thread back to the window."""
    done = Signal(object, object)  # (result, error message or None)
    progress = Signal(int, int)


def _in_thread(relay: _Relay, work) -> None:
    import threading

    def run():
        try:
            relay.done.emit(work(), None)
        except Exception as e:  # noqa: BLE001 - shown to the user as plain words
            relay.done.emit(None, str(e))
    threading.Thread(target=run, daemon=True).start()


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
        self.suggest_button = QPushButton("  Suggest translation"); self.suggest_button.setIcon(icon("refresh"))
        self.suggest_button.setToolTip("Fill empty Chinese and Tamil boxes with a machine suggestion. "
                                       "Runs offline on this computer.")
        self.suggest_button.clicked.connect(self.suggest_translation)
        self.suggest_button.setAutoDefault(False)  # Enter must not start a suggestion
        suggest_row = QHBoxLayout(); suggest_row.setContentsMargins(0, 0, 0, 0)
        suggest_row.addWidget(self.suggest_button); suggest_row.addStretch()
        self.suggest_note = QLabel("Machine suggestion, often wrong. Check and correct the Chinese and Tamil "
                                   "before saving.")
        self.suggest_note.setObjectName("Status"); self.suggest_note.setProperty("kind", "warn")
        self.suggest_note.setWordWrap(True); self.suggest_note.hide()
        self.checked_box = QCheckBox("I have checked and corrected the suggestion")
        self.checked_box.setObjectName("Tick"); self.checked_box.hide()
        self.checked_box.toggled.connect(self._validate)
        for label, w in (("Type", self.kind_box), ("Malay (MyPhIS)", self.key_edit), ("Chinese", self.zh_edit),
                         ("Tamil", self.ta_edit), ("Semai", self.sem_edit), ("Plain Malay", self.plain_edit),
                         ("Pictograms", self.picto_edit), ("Your name", self.name_edit)):
            f.addRow(label, w)
            if w is self.kind_box:
                f.addRow("", self.kind_hint)
            if w is self.key_edit:
                f.addRow("", suggest_row)
            if w is self.ta_edit:
                f.addRow("", self.suggest_note)
                f.addRow("", self.checked_box)
            if isinstance(w, QLineEdit):
                w.textChanged.connect(self._validate)
        self._suggested: dict[str, str] = {}  # language -> text the machine put in that box
        self._suggester: suggest.Suggester | None = None
        self._relay = _Relay(self)
        self._relay.done.connect(self._finished)
        self._relay.progress.connect(self._progress)
        self._busy = None  # what the worker thread is doing: "suggest", "download" or "install"
        self._progress_box: QProgressDialog | None = None
        self._cancel = False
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
        # a box still holding machine text needs the pharmacist's tick before it can be saved
        if self._suggestion_in_boxes() and not self.checked_box.isChecked():
            ok = False
        self.save_word_button.setEnabled(ok)
        if hasattr(self, "suggest_button"):
            self.suggest_button.setEnabled(bool(self.key_edit.text().strip()) and self._busy is None)

    def _boxes(self) -> dict[str, QLineEdit]:
        return {"zh": self.zh_edit, "ta": self.ta_edit}

    def _suggestion_in_boxes(self) -> bool:
        return bool(getattr(self, "_suggested", None)) and any(
            self._boxes()[k].text().strip() for k in self._suggested)

    def _clear_suggestion(self) -> None:
        self._suggested = {}
        self.checked_box.setChecked(False)
        self.checked_box.hide(); self.suggest_note.hide()

    # ---- Suggest translation (offline helper) ----

    def suggest_translation(self) -> None:
        key = " ".join(self.key_edit.text().split())
        if not key or self._busy:
            return
        if suggest.looks_personal(key):
            self._say("This looks like it has patient details (an IC or phone number). Only phrase-list "
                      "wording can be translated.", "error")
            return
        if not suggest.installed():
            self._offer_helper()
            return
        # fill empty boxes, or boxes still holding an earlier untouched suggestion; never the pharmacist's own text
        targets = [k for k, e in self._boxes().items()
                   if not e.text().strip() or e.text() == self._suggested.get(k)]
        if not targets:
            self._say("The Chinese and Tamil boxes already have your wording. Clear a box to get a suggestion "
                      "for it.", "warn")
            return
        if self._suggester is None:
            self._suggester = suggest.Suggester()
        self._busy = "suggest"
        self._validate()
        self._say("Working out a suggestion on this computer… (the first one takes a few seconds)", "ok")
        sug = self._suggester
        _in_thread(self._relay, lambda: (targets, sug.suggest(key, targets)))

    def _offer_helper(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Translation helper needed")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText("Suggestions need the LabelKita translation helper, a one-time download of about "
                    f"{suggest.PACK_SIZE_MB} MB.")
        box.setInformativeText(
            "It runs only on this computer: the wording you type is never sent anywhere. "
            "Suggestions are often wrong, so a pharmacist who reads the language must check each one. "
            "Labels never print a suggestion until you check it and press Save word.\n\n"
            f"Model: {suggest.MODEL_NAME}, free for non-commercial use.")
        dl = box.addButton("Download", QMessageBox.ButtonRole.AcceptRole)
        fromzip = box.addButton("Install from zip file…", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        if box.clickedButton() is dl:
            self.download_helper()
        elif box.clickedButton() is fromzip:
            path, _ = QFileDialog.getOpenFileName(self, "Choose the translation helper zip", "", "Zip files (*.zip)")
            if path:
                self.install_helper(Path(path))

    def download_helper(self) -> None:
        self._busy, self._cancel = "download", False
        self._validate()
        self._progress_box = QProgressDialog("Downloading the translation helper…", "Cancel", 0, 0, self)
        self._progress_box.setWindowTitle("Translation helper")
        self._progress_box.setMinimumDuration(0)
        self._progress_box.canceled.connect(lambda: setattr(self, "_cancel", True))
        self._progress_box.show()
        relay = self._relay

        def work():
            zip_path = suggest.download_pack(lambda d, t: relay.progress.emit(d >> 20, t >> 20),
                                             lambda: self._cancel)
            try:
                suggest.install_from_zip(zip_path)
            finally:
                zip_path.unlink(missing_ok=True)
        _in_thread(relay, work)

    def install_helper(self, zip_path: Path) -> None:
        self._busy = "install"
        self._validate()
        self._say("Installing the translation helper…", "ok")
        _in_thread(self._relay, lambda: suggest.install_from_zip(zip_path))

    def _progress(self, done_mb: int, total_mb: int) -> None:
        if self._progress_box is not None:
            if total_mb:
                self._progress_box.setMaximum(total_mb)
                self._progress_box.setValue(min(done_mb, total_mb))
            self._progress_box.setLabelText(f"Downloading the translation helper… {done_mb} of "
                                            f"{total_mb or suggest.PACK_SIZE_MB} MB")

    def _finished(self, result, error) -> None:
        busy, self._busy = self._busy, None
        if self._progress_box is not None:
            self._progress_box.close(); self._progress_box = None
        self._validate()
        if error:
            self._say(error, "error")
            return
        if busy in ("download", "install"):
            self._say("Translation helper installed. Press Suggest translation again.", "ok")
            return
        targets, got = result
        filled = []
        for k in targets:
            text = got.get(k, "")
            if text:
                self._boxes()[k].setText(text)
                self._suggested[k] = text
                filled.append({"zh": "Chinese", "ta": "Tamil"}[k])
        if not filled:
            self._say("No suggestion came back for this wording.", "warn")
            return
        self.checked_box.setChecked(False)
        self.checked_box.show(); self.suggest_note.show()
        self._validate()
        self._say(f"Suggested {' and '.join(filled)}. Check and correct it, tick the box, then Save word.", "ok")

    def _say(self, text: str, kind: str = "ok") -> None:
        self.status.setProperty("kind", kind)
        self.status.style().unpolish(self.status); self.status.style().polish(self.status)
        self.status.setText(text)

    def done(self, r) -> None:  # noqa: D401 - Qt override: stop the helper when the dialog closes
        if self._suggester is not None:
            self._suggester.close()
            self._suggester = None
        super().done(r)

    def save_word(self) -> None:
        kind, key = self.kind_box.currentData(), " ".join(self.key_edit.text().split())
        base = self._table.lookup(kind, key)
        vals = {"zh": self.zh_edit.text().strip(), "ta": self.ta_edit.text().strip(),
                "sem": self.sem_edit.text().strip(), "plain_ms": self.plain_edit.text().strip()}
        if kind == "template" and any(template_problem(key, x) for x in vals.values()):
            self.status.setText("The sentence pattern is missing a placeholder.")
            return
        keep = lambda new, old: new or old  # noqa: E731  - don't wipe other languages
        if self._suggestion_in_boxes() and not self.checked_box.isChecked():
            self._say("Check the suggested translation and tick the box first.", "error")
            return
        added_by = self.name_edit.text().strip()
        if self._suggestion_in_boxes():
            # tell the phrase list keeper the wording started as a machine suggestion
            added_by += " (machine suggestion, checked)"
        e = PhraseEntry(key=key, kind=kind,
                        zh=keep(vals["zh"], base.zh if base else ""), ta=keep(vals["ta"], base.ta if base else ""),
                        sem=keep(vals["sem"], base.sem if base else ""),
                        plain_ms=keep(vals["plain_ms"], base.plain_ms if base else ""),
                        pictograms=[p.strip() for p in re.split(r"[,;]", self.picto_edit.text()) if p.strip()]
                        or (base.pictograms if base else []),
                        added_by=added_by, verified_by="", source="local")
        self._table.add_local(e)
        self._say(f"Saved '{key}'. It works on this computer now and is marked not yet verified.", "ok")
        for w in (self.key_edit, self.zh_edit, self.ta_edit, self.sem_edit, self.plain_edit, self.picto_edit):
            w.clear()
        self._clear_suggestion()
        self._validate()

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
        pics = sorted(contrib_pictogram_dir().glob("*.svg"))
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(tmp_csv, "local_phrases.csv")
            for p in pics:
                z.write(p, f"pictograms/{p.name}")
        tmp_csv.unlink(missing_ok=True)
        self.status.setText(f"Exported {n} word(s) and {len(pics)} pictogram(s) to {dest.name}. "
                            "Send this file to the phrase list keeper.")
