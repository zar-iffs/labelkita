"""The LabelKita 2.0 window: set up USP once, drop one MyPhIS PDF, check the labels, print.

No language, layout or pictogram choices: every label is MyPhIS's Malay words in large print with
USP pictograms (see labelkita2.labels). Patient details stay in memory only and are cleared when the
PDF is closed or the window shuts."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
                               QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from labelkita import usp
from .icons import icon
from .logo import logo_pixmap
from labelkita.layout import DoesNotFit
from labelkita.model import ReadError
from labelkita.phis_reader import read_phis_pdf
from labelkita.phrases import PhraseTable
from labelkita.render import print_labels as _print_labels

from .. import APP_NAME
from ..labels import build_medicines
from ..settings import Settings
from . import style
from .settings_dialog import segmented
from .widgets import ClickFrame, MedicineCard, icon_button, label, link, shadow, step_row

MIN_W, MIN_H = 760, 480
ROOT_MIN_W, ROOT_MIN_H = 700, 440  # smaller windows scroll as a whole
PREFERRED_W, PREFERRED_H = 1366, 860
TWO_COLUMNS_MIN = 1000   # list width (points) from which medicines sit two to a row
SIZE_NAMES = {"STANDARD_90x60": "9 × 6 cm", "FISICIEN_80x60": "8 × 6 cm"}

SETUP_STEPS = [("Fill in USP's request form", "Use your own work email and accept USP's licence."),
               ("Open USP's email", "Download the GIF zip (not the EPS one) from the link USP sends you."),
               ("Import the zip here", "The pictures are copied unchanged to this computer only.")]
ONE_PDF = "Please drop one PDF at a time (one patient), to avoid mixing up medicines."
NOT_PDF = "That isn't a PDF. Drop the label PDF saved from MyPhIS."


def _centered(inner: QWidget, max_w: int) -> QScrollArea:
    """A page that keeps `inner` centred and at most max_w wide, and scrolls on short screens."""
    host = QWidget(); host.setObjectName("K2Host")
    v = QVBoxLayout(host); v.setContentsMargins(28, 20, 28, 20)
    row = QHBoxLayout()
    inner.setMaximumWidth(max_w)
    row.addStretch(1); row.addWidget(inner, 100); row.addStretch(1)
    v.addStretch(1); v.addLayout(row); v.addStretch(1)
    sa = QScrollArea(); sa.setObjectName("K2Scroll"); sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sa.setWidget(host)
    return sa


class MainWindow(QMainWindow):
    def __init__(self, table: PhraseTable, settings: Settings):
        super().__init__()
        self.table, self.settings = table, settings
        self.setWindowTitle(APP_NAME)
        self.setAcceptDrops(True)
        self._labels = []
        self._meds = []
        self.chinese_dose = False  # per patient: set back to Malay for every new PDF
        self.cards: list[MedicineCard] = []
        self.reload_table = None  # set by the app: a fresh PhraseTable after an update

        root = QWidget(); root.setObjectName("Root")
        v = QVBoxLayout(root); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        v.addWidget(self._header())
        self.message = label("", "MessageStrip")
        self.message.hide()
        holder = QWidget(); hv = QVBoxLayout(holder); hv.setContentsMargins(28, 12, 28, 0); hv.addWidget(self.message)
        self._message_holder = holder
        holder.hide()
        v.addWidget(holder)
        self.stack = QStackedWidget()
        self._setup = self._setup_page()
        self._empty = self._empty_page()
        self._list = self._labels_page()
        for p in (self._setup, self._empty, self._list):
            self.stack.addWidget(p)
        v.addWidget(self.stack, 1)
        # below ROOT_MIN the whole window scrolls rather than squeezing the Print bar
        root.setMinimumSize(ROOT_MIN_W, ROOT_MIN_H)
        outer = QScrollArea(); outer.setObjectName("RootScroll"); outer.setWidgetResizable(True)
        outer.setFrameShape(QFrame.Shape.NoFrame)
        outer.setWidget(root)
        self.setCentralWidget(outer)
        self._scroll.viewport().installEventFilter(self)
        self._last_width = -1
        self._show_page()

    # ---- header
    def _header(self) -> QWidget:
        bar = QFrame(); bar.setObjectName("K2Header")
        h = QHBoxLayout(bar); h.setContentsMargins(28, 12, 28, 12); h.setSpacing(10)
        logo = QLabel(); logo.setPixmap(logo_pixmap(34)); logo.setFixedSize(34, 34)
        h.addWidget(logo)
        h.addSpacing(4)
        h.addWidget(label("LabelKita", "K2Name", wrap=False))
        h.addWidget(label("2.0", "K2Version", wrap=False))
        h.addSpacing(10)
        self.tagline = label("Picture labels for every patient", "K2Tagline", wrap=False)
        h.addWidget(self.tagline)
        h.addStretch(1)
        self.chip = label("Offline · patient data stays on this computer", "K2Chip", wrap=False)
        h.addWidget(self.chip)
        h.addSpacing(6)
        self.help_button = icon_button("help", "Help and questions")
        self.settings_button = icon_button("gear", "Settings")
        self.about_button = icon_button("info", "About and updates")
        self.help_button.clicked.connect(self.show_help)
        self.settings_button.clicked.connect(self.show_settings)
        self.about_button.clicked.connect(self.show_about)
        for b in (self.help_button, self.settings_button, self.about_button):
            h.addWidget(b)
        return bar

    def _fit_header(self) -> None:
        """Narrow windows: the tagline goes first, then the offline chip, so nothing is ever cut off."""
        w = self.width()
        self.tagline.setVisible(w >= 1180)
        self.chip.setVisible(w >= 860)

    # ---- pages
    def _setup_page(self) -> QWidget:
        card = QFrame(); card.setObjectName("K2Card"); shadow(card, 30, 8)
        v = QVBoxLayout(card); v.setContentsMargins(36, 30, 36, 28); v.setSpacing(8)
        v.addWidget(label("ONE-TIME SET-UP", "K2Eyebrow"))
        v.addWidget(label("Add your USP pictograms", "K2Title"))
        v.addWidget(label(f"{APP_NAME} prints USP pictograms. USP licenses them to each pharmacy, so each "
                          "computer imports its own copy. It takes about five minutes, once.", "K2Body"))
        v.addSpacing(10)
        for i, (t, s) in enumerate(SETUP_STEPS, 1):
            v.addWidget(step_row(i, t, s))
            v.addSpacing(4)
        drop = ClickFrame(); drop.setObjectName("K2Drop"); drop.setCursor(Qt.CursorShape.PointingHandCursor)
        dh = QHBoxLayout(drop); dh.setContentsMargins(18, 14, 14, 14); dh.setSpacing(14)
        ic = QLabel(); ic.setPixmap(icon("upload", style.theme.colors()["ACCENT_LINK"], 26).pixmap(26, 26))
        dh.addWidget(ic)
        dv = QVBoxLayout(); dv.setSpacing(0)
        dv.addWidget(label("Drop the USP GIF zip here", "K2StepTitle"))
        dv.addWidget(label("or click to choose it", "K2StepText"))
        dh.addLayout(dv, 1)
        self.import_button = QPushButton("Choose zip…"); self.import_button.setObjectName("K2Primary")
        self.import_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.import_button.clicked.connect(lambda: self.import_usp())
        drop.clicked.connect(lambda: self.import_usp())
        dh.addWidget(self.import_button)
        v.addSpacing(8)
        v.addWidget(drop)
        foot = QHBoxLayout(); foot.setSpacing(16)
        form = link("Open USP's request form ↗")
        form.clicked.connect(self.open_usp_page)
        foot.addWidget(form)
        foot.addStretch(1)
        foot.addWidget(label("USP pictograms © USPC. Never shared or uploaded.", "K2Small", wrap=False))
        v.addSpacing(6)
        v.addLayout(foot)
        return _centered(card, 660)

    def _empty_page(self) -> QWidget:
        box = QWidget()
        v = QVBoxLayout(box); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(20)
        drop = ClickFrame(); drop.setObjectName("K2Drop"); drop.setCursor(Qt.CursorShape.PointingHandCursor)
        drop.clicked.connect(self._choose_pdf)
        dv = QVBoxLayout(drop); dv.setContentsMargins(36, 44, 36, 44); dv.setSpacing(8)
        badge = QLabel(); badge.setObjectName("K2DropBadge"); badge.setFixedSize(64, 64)
        badge.setPixmap(icon("upload", "#FFFFFF", 30).pixmap(30, 30)); badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dv.addWidget(badge, 0, Qt.AlignmentFlag.AlignHCenter)
        dv.addSpacing(8)
        t = label("Drop the MyPhIS label PDF here", "K2DropTitle"); t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dv.addWidget(t)
        s = label("One PDF at a time, so patients never get mixed up. Or click to choose a file.", "K2DropHint")
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dv.addWidget(s)
        v.addWidget(drop)
        steps = label("1  Drop the PDF     ›     2  Check the labels     ›     3  Print", "K2Steps")
        steps.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(steps)
        self.ready_note = label("", "K2Quiet"); self.ready_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addSpacing(12)
        v.addWidget(self.ready_note)
        return _centered(box, 780)

    def _labels_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page); v.setContentsMargins(28, 14, 28, 16); v.setSpacing(12)
        bar = QFrame(); bar.setObjectName("K2Bar")
        h = QHBoxLayout(bar); h.setContentsMargins(18, 10, 18, 10); h.setSpacing(12)
        ic = QLabel(); ic.setPixmap(icon("file", style.theme.colors()["ACCENT_LINK"], 20).pixmap(20, 20))
        h.addWidget(ic)
        self.patient = label("", "K2Patient")
        self.counts = label("", "K2Counts", wrap=False)
        h.addWidget(self.patient, 1)
        h.addWidget(self.counts)
        h.addSpacing(12)
        other = link("Open another PDF"); other.clicked.connect(self._choose_pdf)
        clear = link("Clear", quiet=True); clear.clicked.connect(self.close_document)
        h.addWidget(other); h.addWidget(clear)
        v.addWidget(bar)
        row = QHBoxLayout(); row.setContentsMargins(6, 0, 6, 0); row.setSpacing(10)
        row.addWidget(label("Dose line", "K2Small", wrap=False))
        self.dose_box = segmented([("Malay", False), ("中文", True)], False, self._pick_dose_language)
        self.dose_box.setToolTip("Chinese counting words for how many and how often. Digits stay as MyPhIS wrote them. "
                                 "Wording not yet checked by a Chinese-reading pharmacist.")
        row.addWidget(self.dose_box)
        row.addWidget(label("Chinese wording not yet checked by a Chinese-reading pharmacist",
                            "K2Quiet", wrap=False), 1)
        v.addLayout(row)
        self._scroll = QScrollArea(); self._scroll.setObjectName("K2Scroll"); self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._host = QWidget(); self._host.setObjectName("K2Host")
        self._grid = QGridLayout(self._host); self._grid.setContentsMargins(0, 0, 4, 0); self._grid.setSpacing(14)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._scroll.setWidget(self._host)
        v.addWidget(self._scroll, 1)
        foot = QFrame(); foot.setObjectName("K2Foot")
        f = QHBoxLayout(foot); f.setContentsMargins(20, 10, 12, 10); f.setSpacing(14)
        self.tick_count = label("", "K2TickCount", wrap=False)
        f.addWidget(self.tick_count)
        self.select_button = link("Select none")
        self.select_button.clicked.connect(self._toggle_all)
        f.addWidget(self.select_button)
        f.addStretch(1)
        self.print_note = label("", "K2Small", wrap=False)
        f.addWidget(self.print_note)
        self.print_button = QPushButton("Print labels"); self.print_button.setObjectName("PrintButton")
        self.print_button.setIcon(icon("print", "#FFFFFF", 18)); self.print_button.setIconSize(QSize(18, 18))
        self.print_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.print_button.clicked.connect(self.print_labels)
        f.addWidget(self.print_button)
        v.addWidget(foot)
        return page

    def page(self) -> str:
        return {0: "setup", 1: "empty", 2: "labels"}[self.stack.currentIndex()]

    def _show_page(self) -> None:
        if not usp.installed():
            self.stack.setCurrentWidget(self._setup)
        elif self._meds:
            self.stack.setCurrentWidget(self._list)
        else:
            self.stack.setCurrentWidget(self._empty)
        self._refresh_notes()

    def _refresh_notes(self) -> None:
        size = SIZE_NAMES[self.settings.label_size.name]
        printer = self.settings.printer or "chosen when you print"
        n = sum(1 for f in usp.usp_dir().glob("*.GIF")) if usp.usp_dir().exists() else 0
        self.ready_note.setText(f"USP pictograms ready ({n})  ·  Label {size}  ·  Printer: {printer}")
        self.print_note.setText(f"{size} labels  ·  {printer}" if self.settings.printer else f"{size} labels")

    # ---- messages
    def show_message(self, text: str, kind: str = "") -> None:
        """A message above the page. "ok" ones fade after a while; warnings and errors stay until replaced."""
        self.message.setText(text)
        self.message.setProperty("kind", kind)
        self.message.style().unpolish(self.message); self.message.style().polish(self.message)
        self._message_holder.setVisible(bool(text))
        self.message.setVisible(bool(text))
        if kind == "ok" and text:
            QTimer.singleShot(6000, lambda t=text: self.message.text() == t and self.show_message(""))

    # ---- USP set-up
    def open_usp_page(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(usp.LICENCE_URL))

    def _choose_usp_zip(self) -> str:
        path, _ = QFileDialog.getOpenFileName(self, "Choose the USP pictogram GIF zip", "", "Zip files (*.zip)")
        return path

    def import_usp(self, path: str | Path | None = None) -> bool:
        path = path or self._choose_usp_zip()
        if not path:
            return False
        try:
            n = usp.import_zip(Path(path))
        except usp.ImportFailed as e:
            self.show_message(str(e), "error")
            return False
        self.show_message(f"USP pictograms imported ({n}), kept on this computer only.", "ok")
        self._show_page()
        if self._labels:
            self.rebuild()
        return True

    # ---- opening a PDF
    def _choose_pdf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open MyPhIS label PDF", "", "PDF files (*.pdf)")
        if path:
            self.open_pdf(Path(path))

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.drop_files([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def drop_files(self, files: list[str]) -> None:
        if len(files) != 1:
            self.show_message(ONE_PDF, "error")
            return
        f = files[0]
        if self.page() == "setup" and f.lower().endswith(".zip"):
            self.import_usp(f)
            return
        if not f.lower().endswith(".pdf"):
            self.show_message(NOT_PDF, "error")
            return
        self.open_pdf(Path(f))

    def _pick_dose_language(self, chinese: bool) -> None:
        if chinese != self.chinese_dose:
            self.chinese_dose = chinese
            self.rebuild()

    def _sync_dose_box(self) -> None:
        self.dose_box.buttons[self.chinese_dose].setChecked(True)

    def open_pdf(self, path: Path) -> None:
        self.close_document()
        if not usp.installed():
            self._show_page()
            self.show_message("Add your USP pictograms first, then open the PDF again.", "warn")
            return
        try:
            self._labels = read_phis_pdf(path)
        except ReadError as e:
            self.show_message(f"Can't use this PDF: {e}", "error")
            return
        self.rebuild()

    def close_document(self) -> None:
        self._labels, self._meds = [], []
        self.chinese_dose = False
        self._sync_dose_box()
        self._clear_cards()
        self.show_message("")
        self._show_page()

    def _clear_cards(self) -> None:
        for c in self.cards:
            self._grid.removeWidget(c)
            c.setParent(None); c.deleteLater()
        self.cards = []

    def rebuild(self) -> None:
        self._meds = []
        self._clear_cards()
        if not self._labels:
            self._show_page()
            return
        if not usp.installed():  # the USP folder was emptied while the app was open
            self._show_page()
            self.show_message("The USP pictograms are missing on this computer. Import them again.", "warn")
            return
        try:
            self._meds = build_medicines(self._labels, self.table, self.settings.label_size, self.settings.tag_style,
                                         self.chinese_dose)
        except DoesNotFit as e:
            self._labels = []
            self._show_page()
            self.show_message(f"{e}. Nothing will be printed. Try the 9 × 6 cm label in Settings, "
                              "or use the MyPhIS label for this medicine.", "error")
            return
        except Exception as e:  # never leave the pharmacist with a stale screen
            self._labels = []
            self._show_page()
            self.show_message(f"Something went wrong building the labels ({type(e).__name__}). "
                              "Nothing will be printed.", "error")
            return
        self.cards = [MedicineCard(m) for m in self._meds]
        for c in self.cards:
            c.toggled.connect(self._update_print)
        n_lab = sum(len(m.labels) for m in self._meds)
        self.patient.setText(self._labels[0].patient_name or "Patient")
        n = len(self._meds)
        self.counts.setText(f"{n} medicine{'s' if n != 1 else ''}  ·  {n_lab} labels")
        self._show_page()
        self._reflow(force=True)
        self._update_print()
        flagged = sum(1 for m in self._meds if m.no_picture)
        kept = sum(1 for m in self._meds if m.dose_not_chinese)
        if kept:
            self.show_message(f"{kept} medicine{'s' if kept != 1 else ''} kept the dose line in Malay: not in the "
                              "Chinese set. Explain at the counter. Chinese wording is not yet checked.", "warn")
        elif flagged:
            self.show_message("Ready to print. Some instructions have no USP picture: they are marked in "
                              "yellow. Explain them at the counter.", "warn")
        else:
            self.show_message("Ready to print. Check the labels, and untick any you don't need.", "ok")

    def eventFilter(self, obj, e):
        if obj is self._scroll.viewport() and e.type() == QEvent.Type.Resize:
            self._reflow()
        return super().eventFilter(obj, e)

    def _reflow(self, force: bool = False) -> None:
        if not self.cards:
            return
        avail = self._scroll.viewport().width() - 6
        if avail == self._last_width and not force:
            return
        self._last_width = avail
        cols = 2 if avail >= TWO_COLUMNS_MIN else 1
        width = (avail - self._grid.spacing() * (cols - 1)) // cols
        for c in self.cards:
            self._grid.removeWidget(c)
        for i, c in enumerate(self.cards):
            c.set_width(width)
            self._grid.addWidget(c, i // cols, i % cols, Qt.AlignmentFlag.AlignTop)
        for col in range(2):
            self._grid.setColumnStretch(col, 1 if col < cols else 0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_header()
        QTimer.singleShot(0, self._reflow)

    # ---- ticking and printing
    def _previews(self):
        return [p for c in self.cards for p in c.previews]

    def selected_labels(self) -> list:
        return [p.placed for p in self._previews() if p.tick.isChecked()]

    def _toggle_all(self) -> None:
        on = not all(p.tick.isChecked() for p in self._previews())
        for p in self._previews():
            p.tick.setChecked(on)

    def _update_print(self) -> None:
        total, n = len(self._previews()), len(self.selected_labels())
        self.tick_count.setText(f"{n} of {total} labels ticked")
        self.select_button.setText("Select none" if n == total and total else "Select all")
        self.print_button.setEnabled(n > 0)
        self.print_button.setText(f"  Print {n} label{'s' if n != 1 else ''}" if n else "  Print labels")

    def choose_printer(self) -> QPrinter | None:
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        if self.settings.printer:
            printer.setPrinterName(self.settings.printer)
        dlg = QPrintDialog(printer, self)
        if dlg.exec() != QPrintDialog.DialogCode.Accepted:
            return None
        self.settings.printer = printer.printerName()
        self.settings.save()
        self._refresh_notes()
        return printer

    def print_labels(self) -> None:
        chosen = self.selected_labels()
        if not chosen:
            return
        printer = self.choose_printer()
        if printer is None:
            return
        _print_labels(chosen, printer)
        self.show_message(f"Sent {len(chosen)} label{'s' if len(chosen) != 1 else ''} to the printer.", "ok")

    # ---- settings, help, about
    def apply_settings(self) -> None:
        """After a change in Settings: the skin, then the labels at the new size or tag style."""
        self.settings.save()
        app = QApplication.instance()
        if app is not None and style.theme.current() != self.settings.skin:
            style.apply(app, self.settings.skin)
            for b in (self.help_button, self.settings_button, self.about_button):
                b.setIcon(icon(b.icon_name, style.theme.colors()["MUTED"], 18))
        self._refresh_notes()
        if self._labels:
            self.rebuild()

    def settings_dialog(self):
        from .settings_dialog import SettingsDialog
        return SettingsDialog(self.settings, self.import_usp, self.apply_settings, self)

    def show_settings(self) -> None:
        self.settings_dialog().exec()

    def show_help(self) -> None:
        from .help_dialog import HelpDialog
        HelpDialog(self).exec()

    def about_dialog(self):
        from .about_dialog import AboutDialog

        def updated():
            if self.reload_table:
                self.table = self.reload_table()
            if self._labels:
                self.rebuild()
        return AboutDialog(on_data_updated=updated, parent=self)

    def show_about(self) -> None:
        self.about_dialog().exec()

    # ---- window size
    def fit_to_screen(self) -> bool:
        """Size the window to its screen. True when the screen is small and the window should open maximised."""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return False
        avail = screen.availableGeometry()
        self.setMinimumSize(QSize(min(MIN_W, avail.width() - 40), min(MIN_H, avail.height() - 40)))
        if avail.width() < 1300 or avail.height() < 760:
            return True
        self.resize(min(PREFERRED_W, avail.width() - 48), min(PREFERRED_H, avail.height() - 48))
        frame = self.frameGeometry(); frame.moveCenter(avail.center()); self.move(frame.topLeft())
        return False

    def show_fitted(self) -> None:
        if self.fit_to_screen():
            self.showMaximized()
        else:
            self.show()

    def closeEvent(self, e):
        self.close_document()
        super().closeEvent(e)
