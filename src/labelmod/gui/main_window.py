"""Main window: open a PhIS PDF, choose language and layout, preview, print.

Patient data stays in memory and is dropped when the document is closed.
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from ..layout import DoesNotFit, LabelSize, layout_label
from ..model import Language, Layout, ReadError, UnknownPhrases
from ..phis_reader import read_phis_pdf
from ..phrases import PhraseTable
from ..render import print_labels as _print_labels, render_preview
from ..translate import build_labels
from .unknown_phrases_dialog import UnknownPhrasesDialog

LANGS = [(Language.MALAY, "Bahasa Melayu"), (Language.CHINESE, "中文 (Chinese)"),
         (Language.TAMIL, "தமிழ் (Tamil)"), (Language.SEMAI, "Semai")]
LAYOUTS = [(Layout.STANDARD, "Standard"), (Layout.LOW_VISION, "Low vision (2 labels per medicine)"),
           (Layout.HEARING, "Hearing impaired (pictures)")]
SIZES = [(LabelSize.STANDARD_90x60, "9 x 6 cm"), (LabelSize.FISICIEN_80x60, "8 x 6 cm (FiSiCien)")]
PREVIEW_DPI = 140  # a little larger than real size on a typical screen


class MainWindow(QMainWindow):
    def __init__(self, table: PhraseTable, settings_path: Path):
        super().__init__()
        self.table = table
        self._settings_path = Path(settings_path)
        self._settings = self._load_settings()
        self.label_size = LabelSize[self._settings.get("label_size", LabelSize.STANDARD_90x60.name)]
        self._labels = []
        self._placed = []
        self.unknown_dialog: UnknownPhrasesDialog | None = None
        self.setWindowTitle("Pharmacy Label Modifier")
        self.setAcceptDrops(True)

        root = QWidget(); self.setCentralWidget(root)
        v = QVBoxLayout(root)
        top = QHBoxLayout()
        self.open_button = QPushButton("Open PhIS PDF…")
        self.open_button.clicked.connect(self._choose_pdf)
        self.about_button = QPushButton("About / Updates")
        self.about_button.clicked.connect(self.show_about)
        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.close_document)
        self.lang_box, self.layout_box, self.size_box = QComboBox(), QComboBox(), QComboBox()
        for v_, t in LANGS:
            self.lang_box.addItem(t, v_)
        for v_, t in LAYOUTS:
            self.layout_box.addItem(t, v_)
        for v_, t in SIZES:
            self.size_box.addItem(t, v_)
        self.size_box.setCurrentIndex([s for s, _ in SIZES].index(self.label_size))
        self.lang_box.currentIndexChanged.connect(self.rebuild)
        self.layout_box.currentIndexChanged.connect(self.rebuild)
        self.size_box.currentIndexChanged.connect(lambda _: self.set_label_size(self.size_box.currentData()))
        self.print_button = QPushButton("Print")
        self.print_button.clicked.connect(self.print_labels)
        for w in (self.open_button, QLabel("Language"), self.lang_box, QLabel("Layout"), self.layout_box,
                  QLabel("Label"), self.size_box, self.print_button, self.close_button, self.about_button):
            top.addWidget(w)
        top.addStretch()
        v.addLayout(top)
        self.message = QLabel("Open a label PDF saved from PhIS, or drag it here.")
        self.message.setWordWrap(True)
        v.addWidget(self.message)
        self.unverified_banner = QLabel(
            "Contains a translation that is not yet verified. Check it with the patient if you can.")
        self.unverified_banner.setStyleSheet("background:#ffe680;color:#000;padding:6px;")
        self.unverified_banner.hide()
        v.addWidget(self.unverified_banner)
        self._scroll = QScrollArea(); self._scroll.setWidgetResizable(True)
        self._preview_host = QWidget(); self._preview_layout = QVBoxLayout(self._preview_host)
        self._preview_layout.addStretch()
        self._scroll.setWidget(self._preview_host)
        v.addWidget(self._scroll, 1)
        self.print_button.setEnabled(False)
        self.resize(1000, 750)

    # settings (no patient data)
    def _load_settings(self) -> dict:
        try:
            return json.loads(self._settings_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_settings(self) -> None:
        self._settings_path.parent.mkdir(parents=True, exist_ok=True)
        self._settings_path.write_text(json.dumps(self._settings), encoding="utf-8")

    def set_label_size(self, size: LabelSize) -> None:
        self.label_size = size
        self._settings["label_size"] = size.name
        self._save_settings()
        if self.size_box.currentData() is not size:
            self.size_box.setCurrentIndex([s for s, _ in SIZES].index(size))
        self.rebuild()

    # document
    def _choose_pdf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open PhIS label PDF", "", "PDF files (*.pdf)")
        if path:
            self.open_pdf(Path(path))

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(".pdf")]
        if urls:
            self.open_pdf(Path(urls[0]))

    def open_pdf(self, path: Path) -> None:
        self.close_document()
        try:
            self._labels = read_phis_pdf(path)
        except ReadError as e:
            self.message.setText(f"Can't use this PDF: {e}")
            return
        self.rebuild()

    def close_document(self) -> None:
        self._labels = []
        self._placed = []
        self._clear_previews()
        self.unverified_banner.hide()
        self.print_button.setEnabled(False)
        self.message.setText("Open a label PDF saved from PhIS, or drag it here.")

    def set_choice(self, lang: Language, layout: Layout) -> None:
        self.lang_box.blockSignals(True); self.layout_box.blockSignals(True)
        self.lang_box.setCurrentIndex([l for l, _ in LANGS].index(lang))
        self.layout_box.setCurrentIndex([l for l, _ in LAYOUTS].index(layout))
        self.lang_box.blockSignals(False); self.layout_box.blockSignals(False)
        self.rebuild()

    def rebuild(self, *_):
        self._placed = []
        self._clear_previews()
        self.unverified_banner.hide()
        self.print_button.setEnabled(False)
        if not self._labels:
            return
        lang, layout = self.lang_box.currentData(), self.layout_box.currentData()
        try:
            contents = build_labels(self._labels, lang, layout, self.table)
        except UnknownPhrases as e:
            self.message.setText(f"{len(e.missing)} item(s) need a translation before printing.")
            self._ask_unknown(e.missing)
            return
        except Exception as e:  # never leave the pharmacist with a stale screen
            self.message.setText(f"Something went wrong building the labels ({type(e).__name__}). "
                                 "Nothing will be printed.")
            return
        try:
            self._placed = [layout_label(c, self.label_size) for c in contents]
        except DoesNotFit as e:
            self._placed = []
            self.message.setText(f"{e}. Try the 9 x 6 cm label or the standard layout.")
            return
        for p in self._placed:
            lbl = QLabel()
            pm = QPixmap.fromImage(render_preview(p, PREVIEW_DPI))
            lbl.setPixmap(pm)
            lbl.setFixedSize(pm.size())
            lbl.setStyleSheet("border:1px solid #888; background:white;")
            self._preview_layout.insertWidget(self._preview_layout.count() - 1, lbl, 0, Qt.AlignmentFlag.AlignLeft)
        self.unverified_banner.setVisible(any(p.unverified for p in self._placed))
        self.message.setText(f"{len(self._labels)} medicine(s), {len(self._placed)} label(s) ready to print.")
        self.print_button.setEnabled(True)

    def _ask_unknown(self, missing) -> None:
        d = UnknownPhrasesDialog(missing, self.table, self)
        self.unknown_dialog = d
        d.accepted.connect(lambda: self._save_unknown(d))
        d.rejected.connect(lambda: self.message.setText(
            "Printing needs a translation for every item. Choose another language or add the translation."))
        d.open()

    def _contains_patient_details(self, text: str) -> bool:
        t = " ".join(text.split()).casefold()
        for lab in self._labels:
            for v in (lab.patient_name, lab.ic_number, lab.rn):
                v = " ".join(v.split()).casefold()
                if v and v in t:
                    return True
        return False

    def _save_unknown(self, d: UnknownPhrasesDialog) -> None:
        entries = d.entries()
        if any(self._contains_patient_details(e.key) or
               any(self._contains_patient_details(x) for x in (e.zh, e.ta, e.sem, e.plain_ms))
               for e in entries):
            self.unknown_dialog = None
            self.message.setText("This wording contains the patient's details, so it can't be saved to the "
                                 "phrase list. Use the Malay label for this medicine instead.")
            return
        for e in entries:
            self.table.add_local(e)
        self.unknown_dialog = None
        self.rebuild()

    def _clear_previews(self) -> None:
        while self._preview_layout.count() > 1:
            w = self._preview_layout.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()

    def preview_count(self) -> int:
        return self._preview_layout.count() - 1

    reload_table = None  # set by app: returns a fresh PhraseTable after an update

    def show_about(self) -> None:
        from .about_dialog import AboutDialog

        def updated():
            if self.reload_table:
                self.table = self.reload_table()
            self.rebuild()
        AboutDialog(self.table, on_data_updated=updated, parent=self).exec()

    # printing
    def choose_printer(self) -> QPrinter | None:
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        last = self._settings.get("printer")
        if last:
            printer.setPrinterName(last)
        dlg = QPrintDialog(printer, self)
        if dlg.exec() != QPrintDialog.DialogCode.Accepted:
            return None
        self._settings["printer"] = printer.printerName()
        self._save_settings()
        return printer

    def print_labels(self) -> None:
        if not self._placed:
            return
        printer = self.choose_printer()
        if printer is None:
            return
        _print_labels(self._placed, printer)
        self.message.setText(f"Sent {len(self._placed)} label(s) to the printer.")

    def closeEvent(self, e):
        self.close_document()
        super().closeEvent(e)
