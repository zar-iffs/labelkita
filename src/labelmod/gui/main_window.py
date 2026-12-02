"""Main window: open a PhIS PDF, choose language and layout, preview, print.

Patient data stays in memory and is dropped when the document is closed.
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QGridLayout, QMainWindow, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from ..layout import DoesNotFit, LabelSize, layout_label
from ..model import Language, Layout, ReadError, UnknownPhrases
from ..phis_reader import read_phis_pdf
from ..phrases import PhraseTable
from ..render import print_labels as _print_labels, render_preview
from ..translate import build_labels
from . import theme
from .unknown_phrases_dialog import UnknownPhrasesDialog

LANGS = [(Language.MALAY, "Bahasa Melayu", ""), (Language.CHINESE, "中文", "Chinese"),
         (Language.TAMIL, "தமிழ்", "Tamil"), (Language.SEMAI, "Semai", "")]
LAYOUTS = [(Layout.STANDARD, "Standard", "Same label, translated"),
           (Layout.LOW_VISION, "Low vision", "Large print, 2 labels per medicine"),
           (Layout.HEARING, "Hearing impaired", "Pictures and short wording")]
SIZES = [(LabelSize.STANDARD_90x60, "9 × 6 cm", ""), (LabelSize.FISICIEN_80x60, "8 × 6 cm FiSiCien", "")]
PREVIEW_DPI = 115  # about real size on a typical screen
EMPTY_TEXT = "Open a label PDF saved from PhIS, or drag it onto this window."


class OptionGroup(QWidget):
    """A set of selectable cards (or segments) with a small QComboBox-like API."""
    currentIndexChanged = Signal(int)

    def __init__(self, items, segmented: bool = False):
        super().__init__()
        self._values = [v for v, *_ in items]
        lay = QHBoxLayout(self) if segmented else QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0 if segmented else 6)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for i, (_, title, sub) in enumerate(items):
            if segmented:
                b = QPushButton(title)
                b.setObjectName("Segment")
            else:
                b = QPushButton()
                b.setObjectName("Option")
                inner = QHBoxLayout(b)
                inner.setContentsMargins(14, 9, 14, 9)
                inner.setSpacing(8)
                tl = QLabel(title); tl.setObjectName("OptionTitle")
                inner.addWidget(tl)
                inner.addStretch()
                if sub:
                    sl = QLabel(sub); sl.setObjectName("OptionSub")
                    sl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    inner.addWidget(sl)
                for w in b.findChildren(QLabel):
                    w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                b.setMinimumHeight(42)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._group.addButton(b, i)
            lay.addWidget(b)
        self._group.button(0).setChecked(True)
        self._group.idClicked.connect(self._clicked)
        self._current = 0

    def _clicked(self, i: int) -> None:
        if i != self._current:
            self._current = i
            if not self.signalsBlocked():
                self.currentIndexChanged.emit(i)

    def currentIndex(self) -> int:
        return self._current

    def currentData(self):
        return self._values[self._current]

    def setCurrentIndex(self, i: int) -> None:
        self._group.button(i).setChecked(True)
        self._clicked(i)


class DropZone(QFrame):
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("DropZone")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(96)
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(2)
        self.title = QLabel("Drop the PhIS label PDF here")
        self.title.setObjectName("DropTitle")
        self.hint = QLabel("or click to browse")
        self.hint.setObjectName("DropHint")
        for w in (self.title, self.hint):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            v.addWidget(w)

    def mouseReleaseEvent(self, e):
        self.clicked.emit()

    def set_loaded(self, n: int | None) -> None:
        self.setProperty("loaded", n is not None)
        if n is None:
            self.title.setText("Drop the PhIS label PDF here")
            self.hint.setText("or click to browse")
        else:
            self.title.setText(f"{n} medicine{'s' if n != 1 else ''} loaded")
            self.hint.setText("Click to open a different PDF")
        self.style().unpolish(self)
        self.style().polish(self)


def _section(title: str) -> QLabel:
    lbl = QLabel(title.upper())
    lbl.setObjectName("SectionTitle")
    return lbl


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
        self.setStyleSheet(theme.STYLESHEET)

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # header
        header = QWidget(); header.setObjectName("Header")
        h = QHBoxLayout(header); h.setContentsMargins(24, 14, 20, 14)
        titles = QVBoxLayout(); titles.setSpacing(0)
        t = QLabel("Pharmacy Label Modifier"); t.setObjectName("AppTitle")
        s = QLabel("Translated and accessible medicine labels from PhIS"); s.setObjectName("AppSubtitle")
        titles.addWidget(t); titles.addWidget(s)
        h.addLayout(titles)
        h.addStretch()
        badge = QLabel("Offline · patient data stays on this computer"); badge.setObjectName("Badge")
        h.addWidget(badge)
        h.addSpacing(12)
        self.about_button = QPushButton("About && updates"); self.about_button.setObjectName("Ghost")
        self.about_button.clicked.connect(self.show_about)
        h.addWidget(self.about_button)
        outer.addWidget(header)

        body = QHBoxLayout(); body.setSpacing(0)
        outer.addLayout(body, 1)

        # sidebar
        side = QWidget(); side.setObjectName("Sidebar"); side.setFixedWidth(340)
        sv = QVBoxLayout(side); sv.setContentsMargins(22, 20, 22, 20); sv.setSpacing(8)
        sv.addWidget(_section("1  PhIS label"))
        self.drop_zone = DropZone()
        self.drop_zone.clicked.connect(self._choose_pdf)
        sv.addWidget(self.drop_zone)
        self.close_button = QPushButton("Clear"); self.close_button.setObjectName("Link")
        self.close_button.clicked.connect(self.close_document)
        self.close_button.hide()
        sv.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignRight)
        sv.addSpacing(6)
        sv.addWidget(_section("2  Language"))
        self.lang_box = OptionGroup(LANGS)
        sv.addWidget(self.lang_box)
        sv.addSpacing(6)
        sv.addWidget(_section("3  Layout"))
        self.layout_box = OptionGroup(LAYOUTS)
        sv.addWidget(self.layout_box)
        sv.addSpacing(6)
        sv.addWidget(_section("Label size"))
        self.size_box = OptionGroup(SIZES, segmented=True)
        self.size_box.blockSignals(True)
        self.size_box.setCurrentIndex([s for s, *_ in SIZES].index(self.label_size))
        self.size_box.blockSignals(False)
        sv.addWidget(self.size_box)
        sv.addStretch()
        self.message = QLabel(EMPTY_TEXT); self.message.setObjectName("Status"); self.message.setWordWrap(True)
        sv.addWidget(self.message)
        self.print_button = QPushButton("Print labels"); self.print_button.setObjectName("Primary")
        self.print_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.print_button.clicked.connect(self.print_labels)
        sv.addWidget(self.print_button)
        body.addWidget(side)

        self.lang_box.currentIndexChanged.connect(self.rebuild)
        self.layout_box.currentIndexChanged.connect(self.rebuild)
        self.size_box.currentIndexChanged.connect(lambda _: self.set_label_size(self.size_box.currentData()))

        # preview
        area = QWidget(); area.setObjectName("PreviewArea")
        av = QVBoxLayout(area); av.setContentsMargins(28, 22, 28, 0); av.setSpacing(10)
        top = QHBoxLayout()
        pt = QLabel("Preview"); pt.setObjectName("PreviewTitle")
        self.preview_meta = QLabel(""); self.preview_meta.setObjectName("PreviewMeta")
        top.addWidget(pt); top.addSpacing(8); top.addWidget(self.preview_meta); top.addStretch()
        av.addLayout(top)
        self.unverified_banner = QLabel(
            "Contains a translation that is not yet verified. Check it with the patient if you can.")
        self.unverified_banner.setObjectName("Banner")
        self.unverified_banner.setWordWrap(True)
        self.unverified_banner.hide()
        av.addWidget(self.unverified_banner)
        self._scroll = QScrollArea(); self._scroll.setObjectName("PreviewScroll"); self._scroll.setWidgetResizable(True)
        self._preview_host = QWidget(); self._preview_host.setObjectName("PreviewHost")
        self._preview_layout = QGridLayout(self._preview_host)
        self._preview_layout.setContentsMargins(4, 4, 4, 24); self._preview_layout.setSpacing(18)
        self._preview_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._empty = QLabel("Your labels will appear here.")
        self._empty.setObjectName("Empty"); self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll.setWidget(self._preview_host)
        av.addWidget(self._empty, 1)
        av.addWidget(self._scroll, 1)
        self._scroll.hide()
        self._scroll.viewport().installEventFilter(self)
        body.addWidget(area, 1)

        self.print_button.setEnabled(False)
        self.resize(1180, 780)
        self.setMinimumSize(QSize(980, 640))

    # status line
    def _status(self, text: str, kind: str = "") -> None:
        self.message.setText(text)
        self.message.setProperty("kind", kind)
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)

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
            self.size_box.blockSignals(True)
            self.size_box.setCurrentIndex([s for s, *_ in SIZES].index(size))
            self.size_box.blockSignals(False)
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
            self._status(f"Can't use this PDF: {e}", "error")
            return
        self.drop_zone.set_loaded(len(self._labels))
        self.close_button.show()
        self.rebuild()

    def close_document(self) -> None:
        self._labels = []
        self._placed = []
        self._clear_previews()
        self.unverified_banner.hide()
        self.print_button.setEnabled(False)
        self.drop_zone.set_loaded(None)
        self.close_button.hide()
        self._status(EMPTY_TEXT)

    def set_choice(self, lang: Language, layout: Layout) -> None:
        self.lang_box.blockSignals(True); self.layout_box.blockSignals(True)
        self.lang_box.setCurrentIndex([l for l, *_ in LANGS].index(lang))
        self.layout_box.setCurrentIndex([l for l, *_ in LAYOUTS].index(layout))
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
            self._status(f"{len(e.missing)} item(s) need a translation before printing.", "warn")
            self._ask_unknown(e.missing)
            return
        except Exception as e:  # never leave the pharmacist with a stale screen
            self._status(f"Something went wrong building the labels ({type(e).__name__}). "
                         "Nothing will be printed.", "error")
            return
        try:
            self._placed = [layout_label(c, self.label_size) for c in contents]
        except DoesNotFit as e:
            self._placed = []
            self._status(f"{e}. Try the 9 × 6 cm label or the standard layout.", "error")
            return
        self._cards = [self._card(p, i) for i, p in enumerate(self._placed)]
        self._reflow()
        self._empty.hide()
        self._scroll.show()
        self.unverified_banner.setVisible(any(p.unverified for p in self._placed))
        n_med, n_lab = len(self._labels), len(self._placed)
        self.preview_meta.setText(f"{n_med} medicine{'s' if n_med != 1 else ''} · {n_lab} label"
                                  f"{'s' if n_lab != 1 else ''} · {self.size_box._group.checkedButton().text()}")
        self._status("Ready to print. Check the preview first.", "ok")
        self.print_button.setText(f"Print {n_lab} label{'s' if n_lab != 1 else ''}")
        self.print_button.setEnabled(True)

    def _reflow(self) -> None:
        cards = getattr(self, "_cards", [])
        if not cards:
            return
        w = cards[0].sizeHint().width() + self._preview_layout.spacing()
        avail = self._scroll.viewport().width() - 8 + self._preview_layout.spacing()
        cols = max(1, min(2, avail // max(1, w)))
        if cols == getattr(self, "_cols", None) and self._preview_layout.count() == len(cards):
            return
        self._cols = cols
        for c in cards:
            self._preview_layout.removeWidget(c)
        for i, c in enumerate(cards):
            self._preview_layout.addWidget(c, i // cols, i % cols)

    def eventFilter(self, obj, e):
        if obj is self._scroll.viewport() and e.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self._reflow)
        return super().eventFilter(obj, e)

    def _card(self, placed, i: int) -> QWidget:
        card = QWidget()
        v = QVBoxLayout(card); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(6)
        lay = self.layout_box.currentData()
        n = (i // 2 + 1, i % 2 + 1) if lay is Layout.LOW_VISION else (i + 1, None)
        cap = QLabel(f"Medicine {n[0]}" + (f" · label {n[1]} of 2" if n[1] else ""))
        cap.setObjectName("Caption")
        v.addWidget(cap)
        lbl = QLabel()
        pm = QPixmap.fromImage(render_preview(placed, PREVIEW_DPI))
        lbl.setPixmap(pm)
        lbl.setFixedSize(pm.size())
        lbl.setStyleSheet("background:white; border-radius: 6px;")
        shadow = QGraphicsDropShadowEffect(lbl)
        shadow.setBlurRadius(24); shadow.setOffset(0, 4); shadow.setColor(QColor(16, 32, 48, 40))
        lbl.setGraphicsEffect(shadow)
        v.addWidget(lbl)
        return card

    def _ask_unknown(self, missing) -> None:
        d = UnknownPhrasesDialog(missing, self.table, self)
        self.unknown_dialog = d
        d.accepted.connect(lambda: self._save_unknown(d))
        d.rejected.connect(lambda: self._status(
            "Printing needs a translation for every item. Choose another language or add the translation.",
            "warn"))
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
            self._status("This wording contains the patient's details, so it can't be saved to the "
                         "phrase list. Use the Malay label for this medicine instead.", "error")
            return
        for e in entries:
            self.table.add_local(e)
        self.unknown_dialog = None
        self.rebuild()

    def _clear_previews(self) -> None:
        self._cards = []
        self._cols = None
        while self._preview_layout.count():
            w = self._preview_layout.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        self.preview_meta.setText("")
        self.print_button.setText("Print labels")
        self._scroll.hide()
        self._empty.show()

    def preview_count(self) -> int:
        return self._preview_layout.count()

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
        self._status(f"Sent {len(self._placed)} label(s) to the printer.", "ok")

    def closeEvent(self, e):
        self.close_document()
        super().closeEvent(e)
