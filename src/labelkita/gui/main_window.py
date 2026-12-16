"""Main window: open a MyPhIS PDF, choose language and layout, preview, print.

Patient data stays in memory and is dropped when the document is closed.
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPixmap, QShortcut
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (QApplication, QBoxLayout, QButtonGroup, QCheckBox, QFileDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QGridLayout, QMainWindow, QDialog, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from ..layout import DoesNotFit, LabelSize, layout_labels
from ..model import Language, Layout, ReadError, UnknownPhrases
from ..phis_reader import read_phis_pdf
from ..phrases import PhraseTable, norm
from ..render import print_labels as _print_labels, render_preview
from ..translate import build_labels
from .. import usp
from . import theme
from .icons import icon
from .logo import logo_icon, logo_pixmap
from .unknown_phrases_dialog import UnknownPhrasesDialog

LANGS = [(Language.CHINESE, "中文", "Chinese"), (Language.TAMIL, "தமிழ்", "Tamil"),
         (Language.SEMAI, "Semai", "Orang Asli")]
LAYOUTS = [(Layout.STANDARD, "Standard", "Same label, translated"),
           (Layout.LOW_VISION, "Low vision", "Large print, 2 labels per medicine"),
           (Layout.HEARING, "Hearing impaired", "Pictures and short wording")]
PICTO_SETS = [("ours", "LabelKita", ""), ("usp", "USP", "")]
TAG_STYLES = [("outline", "Outline", ""), ("black", "Black", "")]  # how "what it's for" is printed
USP_NOTICE = (
    "USP Pictograms are licensed by The United States Pharmacopeial Convention to each user, "
    "free of charge. LabelKita cannot include them, so each user gets them from USP with their "
    "own email:\n\n"
    "1. Open the USP Pictograms page:\n    {url}\n"
    "2. Fill in the form and accept the USP Pictogram License Agreement.\n"
    "3. USP emails you the download links.\n"
    "4. Download the GIF zip (not the EPS one).\n"
    "5. Come back here and choose that zip.\n\n"
    "LabelKita copies the images unchanged, with their caption and USP copyright mark, onto this "
    "computer only. They must not be modified, shared, sold or used as the only instruction for "
    "the patient.\n\n"
    "Where USP has no pictogram for an instruction, the label gets words only.")
SIZES = [(LabelSize.STANDARD_90x60, "9 × 6 cm", ""), (LabelSize.FISICIEN_80x60, "8 × 6 cm FiSiCien", "")]
PREVIEW_RENDER_DPI = 300  # previews are drawn sharp once, then scaled to fit the window
PREVIEW_MIN_W, PREVIEW_MAX_W = 260, 420  # card width range in screen points (Fit)
# Preview zoom, display only: printing never looks at it. 100% = the label's real size on screen
# (96 screen points per inch, which Windows display scaling then enlarges like everything else).
ZOOM_STEPS = (50, 67, 75, 90, 100, 110, 125, 150, 175, 200, 250, 300, 400)
SCREEN_PT_PER_MM = 96 / 25.4
SIDEBAR_WIDTH = 390  # fits "Hearing impaired · Pictures and short wording" on one line at 100%
PREFERRED_W, PREFERRED_H = 1320, 860
MIN_W, MIN_H = 780, 500  # smallest size the fit check passes at; below it the window scrolls
SMALL_SCREEN_W, SMALL_SCREEN_H = 1280, 760  # below this (after scaling) the window opens maximised
EMPTY_TEXT = "Drop one MyPhIS label PDF to start."


class OptionCard(QPushButton):
    """A selectable card: title on the left, a short note on the right. When the two don't fit on
    one line (long words, large Windows text scaling), the note moves under the title instead of
    being cut off."""
    MARGINS = (14, 9, 14, 9)

    def __init__(self, title: str, sub: str = ""):
        super().__init__()
        self.setObjectName("Option")
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(*self.MARGINS)
        self._grid.setHorizontalSpacing(10)
        self._grid.setVerticalSpacing(1)
        self.title_label = QLabel(title); self.title_label.setObjectName("OptionTitle")
        self.sub_label = QLabel(sub) if sub else None
        for w in (self.title_label, self.sub_label):
            if w is not None:
                w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        if self.sub_label is not None:
            self.sub_label.setObjectName("OptionSub")
        self.stacked = None
        self._arrange(False)

    def _arrange(self, stacked: bool) -> None:
        # some scripts (Tamil) can measure narrower than they draw; never give the title less than it needs
        self.title_label.setMinimumWidth(self._label_width(self.title_label))
        if self.sub_label is None:
            stacked = False
        if stacked == self.stacked:
            return
        self.stacked = stacked
        for w in (self.title_label, self.sub_label):
            if w is not None:
                self._grid.removeWidget(w)
        self._grid.addWidget(self.title_label, 0, 0)
        if self.sub_label is not None:
            if stacked:
                self._grid.addWidget(self.sub_label, 1, 0)
                self.sub_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                self._grid.setColumnStretch(1, 0)
            else:
                self._grid.addWidget(self.sub_label, 0, 1)
                self.sub_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self._grid.setColumnStretch(1, 1)
        self._grid.invalidate()
        self.updateGeometry()

    def _label_width(self, w: QLabel | None) -> int:
        if w is None:
            return 0
        w.ensurePolished()
        return w.fontMetrics().horizontalAdvance(w.text()) + 4

    def one_line_width(self) -> int:
        l, _, r, _ = self.MARGINS
        extra = (self._grid.horizontalSpacing() + self._label_width(self.sub_label)) if self.sub_label else 0
        return l + r + 4 + self._label_width(self.title_label) + extra  # + 4 for the selected border

    def resizeEvent(self, e):
        group = self.parentWidget()
        if isinstance(group, OptionGroup):
            group.arrange_cards(e.size().width())  # all cards in a group switch together, so they line up
        else:
            self._arrange(self.one_line_width() > e.size().width())
        super().resizeEvent(e)

    def sizeHint(self) -> QSize:
        h = self._grid.sizeHint().height()
        return QSize(self.one_line_width(), max(42, h))

    def minimumSizeHint(self) -> QSize:
        l, _, r, _ = self.MARGINS
        w = l + r + 4 + max(self._label_width(self.title_label), self._label_width(self.sub_label))
        return QSize(w, self.sizeHint().height())


class Toast(QFrame):
    """A quiet status strip at the top of the preview panel, in the layout, so it never covers a control.
    Good news fades away by itself; problems stay until the pharmacist closes them or something changes."""
    OK_SECONDS = 5

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Toast")
        h = QHBoxLayout(self); h.setContentsMargins(12, 7, 6, 7); h.setSpacing(6)
        self.label = QLabel(""); self.label.setObjectName("Status"); self.label.setWordWrap(True)
        h.addWidget(self.label, 1)
        self.close_button = QPushButton("×"); self.close_button.setObjectName("ToastClose")
        self.close_button.setFixedSize(24, 24); self.close_button.setToolTip("Close")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.hide)
        h.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        self._timer = QTimer(self); self._timer.setSingleShot(True); self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, text: str, kind: str) -> None:
        for w in (self, self.label):
            w.setProperty("kind", kind)
            w.style().unpolish(w); w.style().polish(w)
        self.label.setText(text)
        self._timer.stop()
        if not text:
            self.hide()
            return
        if kind in ("ok", ""):
            self._timer.start(int(self.OK_SECONDS * 1000))
        self.show()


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
                b = OptionCard(title, sub)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Policy.Expanding,
                            QSizePolicy.Policy.Fixed)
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

    def arrange_cards(self, width: int) -> None:
        cards = [b for b in self._group.buttons() if isinstance(b, OptionCard)]
        stacked = any(c.one_line_width() > width for c in cards)
        for c in cards:
            c._arrange(stacked)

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
        self.title = QLabel("Drop the MyPhIS label PDF here")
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
            self.title.setText("Drop the MyPhIS label PDF here")
            self.hint.setText("or click to browse")
        else:
            self.title.setText(f"{n} medicine{'s' if n != 1 else ''} loaded")
            self.hint.setText("Click to open a different PDF")
        self.style().unpolish(self)
        self.style().polish(self)


def _step(num: str | None, title: str) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w); h.setContentsMargins(0, 4, 0, 2); h.setSpacing(10)
    if num:
        n = QLabel(num); n.setObjectName("StepNum"); n.setFixedSize(26, 26)
        n.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h.addWidget(n)
    t = QLabel(title); t.setObjectName("StepTitle" if num else "SectionTitle")
    h.addWidget(t); h.addStretch()
    return w


def _glass() -> QFrame:
    f = QFrame(); f.setObjectName("Glass")
    return f


def _icon_button(name: str, tip: str) -> QPushButton:
    b = QPushButton(); b.setObjectName("IconButton"); b.setIcon(icon(name, "#FFFFFF", 22))
    b.setIconSize(QSize(22, 22)); b.setFixedSize(46, 46); b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    shadow = QGraphicsDropShadowEffect(b)
    shadow.setBlurRadius(18); shadow.setOffset(0, 4); shadow.setColor(QColor(*map(int, theme.colors()["SHADOW"].split(","))))
    b.setGraphicsEffect(shadow)
    return b


class _Root(QWidget):
    """The window's content. Its own minimum (MIN_W x MIN_H) decides when the window scrolls, not the
    height its wrapped text would like, so on a normal screen it lays out exactly as without scrolling."""

    def hasHeightForWidth(self) -> bool:
        return False

    def heightForWidth(self, width: int) -> int:  # QScrollArea asks the layout's value directly
        return -1


class MainWindow(QMainWindow):
    def __init__(self, table: PhraseTable, settings_path: Path):
        super().__init__()
        self.table = table
        self._settings_path = Path(settings_path)
        self._settings = self._load_settings()
        self.label_size = LabelSize[self._settings.get("label_size", LabelSize.STANDARD_90x60.name)]
        self._labels = []
        self._placed = []
        self.tick_boxes: list[QCheckBox] = []
        self.unknown_dialog: UnknownPhrasesDialog | None = None
        self._malay_indications: set[str] = set()  # this PDF only: indications printed in Malay for now
        self.setWindowTitle("LabelKita")
        self.setWindowIcon(logo_icon())
        self.setAcceptDrops(True)
        self.skin = theme.set_current(self._settings.get("skin", theme.DEFAULT_SKIN))
        self.setStyleSheet(theme.stylesheet(self.skin))

        root = _Root(); root.setObjectName("Root")
        # On a screen smaller than the window's minimum (a small laptop at 175-200% Windows scaling) the
        # whole window scrolls instead of squeezing text until it is cut off. On a normal screen the
        # window is never smaller than this and no scroll bar appears.
        self._root_scroll = QScrollArea(); self._root_scroll.setObjectName("RootScroll")
        self._root_scroll.setWidgetResizable(True); self._root_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._root_scroll.setWidget(root)
        self.setCentralWidget(self._root_scroll)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(18, 16, 18, 18)
        outer.setSpacing(14)

        # header
        header = _glass()
        h = QHBoxLayout(header); h.setContentsMargins(18, 12, 14, 12); h.setSpacing(12)
        logo = QLabel(); logo.setPixmap(logo_pixmap(50)); logo.setFixedSize(50, 50)
        h.addWidget(logo)
        titles = QVBoxLayout(); titles.setSpacing(0)
        t = QLabel("LabelKita"); t.setObjectName("AppTitle")
        s_ = QLabel("Our label, for every patient: translated, large print, or pictures"); s_.setObjectName("AppSubtitle")
        self.subtitle = s_
        titles.addWidget(t); titles.addWidget(s_)
        h.addLayout(titles)
        h.addStretch()
        badge = QLabel("Offline  ·  patient data stays on this computer"); badge.setObjectName("Badge")
        self.badge = badge  # hidden on narrow windows so the subtitle has room (About says the same)
        h.addWidget(badge)
        h.addSpacing(8)
        self.help_button = _icon_button("help", "How this works & FAQ")
        self.help_button.clicked.connect(self.show_help)
        self.contribute_button = _icon_button("contribute", "Contribute words or pictograms")
        self.contribute_button.clicked.connect(self.show_contribute)
        self.about_button = _icon_button("info", "About & check for updates")
        self.about_button.clicked.connect(self.show_about)
        self.skin_button = _icon_button("sun", "")
        self.skin_button.clicked.connect(self.toggle_skin)
        self._refresh_skin_button()
        for bt in (self.skin_button, self.help_button, self.contribute_button, self.about_button):
            h.addWidget(bt)
        outer.addWidget(header)

        body = QHBoxLayout(); body.setSpacing(14)
        outer.addLayout(body, 1)

        # left: steps
        side = _glass(); side.setFixedWidth(SIDEBAR_WIDTH)
        side_v = QVBoxLayout(side); side_v.setContentsMargins(0, 0, 0, 0); side_v.setSpacing(0)
        steps = QWidget(); steps.setObjectName("SideHost")
        sv = QVBoxLayout(steps); sv.setContentsMargins(20, 16, 20, 8); sv.setSpacing(8)
        self._side_scroll = QScrollArea(); self._side_scroll.setObjectName("SideScroll")
        self._side_scroll.setWidgetResizable(True); self._side_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._side_scroll.setWidget(steps)
        side_v.addWidget(self._side_scroll, 1)
        bottom = QVBoxLayout(); bottom.setContentsMargins(20, 6, 20, 18); bottom.setSpacing(8)
        side_v.addLayout(bottom)
        sv.addWidget(_step("1", "Drop the MyPhIS label"))
        self.drop_zone = DropZone()
        self.drop_zone.clicked.connect(self._choose_pdf)
        sv.addWidget(self.drop_zone)
        self.close_button = QPushButton("Clear"); self.close_button.setObjectName("Link")
        self.close_button.clicked.connect(self.close_document)
        self.close_button.hide()
        sv.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignRight)
        sv.addWidget(_step("2", "Choose a language"))
        self.lang_box = OptionGroup(LANGS)
        sv.addWidget(self.lang_box)
        sv.addSpacing(4)
        sv.addWidget(_step("3", "Choose a layout"))
        self.layout_box = OptionGroup(LAYOUTS)
        sv.addWidget(self.layout_box)
        sv.addSpacing(4)
        sv.addWidget(_step(None, "Label size"))
        self.size_box = OptionGroup(SIZES, segmented=True)
        self.size_box.blockSignals(True)
        self.size_box.setCurrentIndex([s for s, *_ in SIZES].index(self.label_size))
        self.size_box.blockSignals(False)
        sv.addWidget(self.size_box)
        sv.addSpacing(4)
        sv.addWidget(_step(None, "Pictograms"))
        self.picto_box = OptionGroup(PICTO_SETS, segmented=True)
        self.pictogram_set = self._settings.get("pictogram_set", "ours")
        if self.pictogram_set == "usp" and not usp.installed():
            self.pictogram_set = "ours"
        self._show_picto_set()
        sv.addWidget(self.picto_box)
        self.usp_button = QPushButton(); self.usp_button.setObjectName("Link")
        self.usp_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.usp_button.clicked.connect(lambda: self.import_usp())
        self._refresh_usp_button()
        sv.addWidget(self.usp_button, 0, Qt.AlignmentFlag.AlignRight)
        sv.addWidget(_step(None, "Indication tag"))
        self.tag_box = OptionGroup(TAG_STYLES, segmented=True)
        self.tag_style = self._settings.get("indication_tag", "outline")
        if self.tag_style not in [v for v, *_ in TAG_STYLES]:
            self.tag_style = "outline"
        self.tag_box.setCurrentIndex([v for v, *_ in TAG_STYLES].index(self.tag_style))
        self.tag_box.setToolTip("Outline prints well on any label printer. Black stands out more; "
                                "check a test print first.")
        sv.addWidget(self.tag_box)
        sv.addStretch()
        self.toast = Toast()
        self.message = self.toast.label
        self.message.setText(EMPTY_TEXT)
        self._side = side
        self.print_button = QPushButton("  Print labels"); self.print_button.setObjectName("Primary")
        self.print_button.setIcon(icon("print", "#FFFFFF", 22)); self.print_button.setIconSize(QSize(22, 22))
        self.print_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.print_button.clicked.connect(self.print_labels)
        bottom.addWidget(self.print_button)
        body.addWidget(side)

        self.lang_box.currentIndexChanged.connect(self.rebuild)
        self.layout_box.currentIndexChanged.connect(self.rebuild)
        self.size_box.currentIndexChanged.connect(lambda _: self.set_label_size(self.size_box.currentData()))
        self.picto_box.currentIndexChanged.connect(lambda _: self.set_pictogram_set(self.picto_box.currentData()))
        self.tag_box.currentIndexChanged.connect(lambda _: self.set_tag_style(self.tag_box.currentData()))

        # right: preview
        area = _glass()
        av = QVBoxLayout(area); av.setContentsMargins(22, 16, 22, 10); av.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(_step("4", "Check and print"))
        self.preview_meta = QLabel(""); self.preview_meta.setObjectName("PreviewMeta")
        self.preview_meta.setWordWrap(True); self.preview_meta.hide()
        self.select_all_button = QPushButton("Select all"); self.select_all_button.setObjectName("Link")
        self.select_none_button = QPushButton("Select none"); self.select_none_button.setObjectName("Link")
        self.select_all_button.clicked.connect(lambda: self.select_all(True))
        self.select_none_button.clicked.connect(lambda: self.select_all(False))
        for b_ in (self.select_all_button, self.select_none_button):
            b_.setCursor(Qt.CursorShape.PointingHandCursor); b_.hide()
        top.addStretch()
        top.addWidget(self.select_all_button); top.addWidget(self.select_none_button)
        av.addLayout(top)
        av.addWidget(self.toast)  # status messages: under the heading, pushing the previews down, never on top
        self._preview_area = area
        meta_row = self._meta_row = QBoxLayout(QBoxLayout.Direction.LeftToRight); meta_row.setSpacing(10)
        meta_row.addWidget(self.preview_meta, 1)  # own line, so it is never squeezed by Select all/none
        self.zoom_bar = self._zoom_bar()
        meta_row.addWidget(self.zoom_bar, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        av.addLayout(meta_row)
        self.unverified_banner = QLabel(
            "Contains a translation that is not yet verified. Check it with the patient if you can.")
        self.unverified_banner.setObjectName("Banner")
        self.unverified_banner.setWordWrap(True)
        self.unverified_banner.hide()
        av.addWidget(self.unverified_banner)
        self._scroll = QScrollArea(); self._scroll.setObjectName("PreviewScroll"); self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._preview_host = QWidget(); self._preview_host.setObjectName("PreviewHost")
        self._preview_layout = QGridLayout(self._preview_host)
        self._preview_layout.setContentsMargins(4, 4, 4, 18); self._preview_layout.setSpacing(18)
        self._preview_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._empty = QLabel("Your labels will appear here.\nOne patient's PDF at a time.")
        self._empty.setObjectName("Empty"); self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll.setWidget(self._preview_host)
        av.addWidget(self._empty, 1)
        av.addWidget(self._scroll, 1)
        self._scroll.hide()
        self._scroll.viewport().installEventFilter(self)
        z = self._settings.get("preview_zoom", "fit")
        self._zoom: int | None = z if z in ZOOM_STEPS else None  # None = fit the preview panel
        self._wheel_delta = 0
        # each key once: two shortcuts on the same key cancel each other out in Qt
        for keys, slot in ((("Ctrl++", "Ctrl+="), self.zoom_in), (("Ctrl+-",), self.zoom_out),
                           (("Ctrl+0",), self.zoom_fit)):
            for k in keys:
                sc = QShortcut(QKeySequence(k), self)
                sc.setContext(Qt.ShortcutContext.WindowShortcut)
                sc.activated.connect(slot)
        self._refresh_zoom_bar()
        body.addWidget(area, 1)

        self.print_button.setEnabled(False)
        root.setMinimumSize(QSize(MIN_W, MIN_H))
        self.resize(PREFERRED_W, PREFERRED_H)

    def fit_to_screen(self) -> bool:
        """Size the window to the screen it opens on (after Windows display scaling).
        Returns True when the screen is small and the window should open maximised."""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return False
        avail = screen.availableGeometry()
        # never ask for a window bigger than the screen; below MIN_W x MIN_H the content scrolls
        self.setMinimumSize(QSize(min(MIN_W, avail.width() - 40), min(MIN_H, avail.height() - 40)))
        if avail.width() < SMALL_SCREEN_W or avail.height() < SMALL_SCREEN_H:
            return True
        w = min(PREFERRED_W, avail.width() - 48)
        h = min(PREFERRED_H, avail.height() - 48)
        self.resize(w, h)
        frame = self.frameGeometry()
        frame.moveCenter(avail.center())
        self.move(frame.topLeft())
        return False

    def show_fitted(self) -> None:
        if self.fit_to_screen():
            self.showMaximized()
        else:
            self.show()

    # status line
    def _status(self, text: str, kind: str = "") -> None:
        """Show a message at the top of the preview panel. "ok" fades by itself; warnings and errors stay
        until closed with × or replaced."""
        self.toast.show_message(text, kind)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_header()

    def _fit_header(self) -> None:
        fm_sub, fm_badge = self.subtitle.fontMetrics(), self.badge.fontMetrics()
        # outer + header margins, logo, spacings and the four round buttons
        fixed = 36 + 32 + 50 + 12 * 7 + 8 + 4 * 46
        need = fixed + fm_sub.horizontalAdvance(self.subtitle.text()) + fm_badge.horizontalAdvance(self.badge.text())
        self.badge.setVisible(self.width() >= need)

    # settings (no patient data)
    def _load_settings(self) -> dict:
        try:
            return json.loads(self._settings_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_settings(self) -> None:
        self._settings_path.parent.mkdir(parents=True, exist_ok=True)
        self._settings_path.write_text(json.dumps(self._settings), encoding="utf-8")

    # skins change only the app's screens; printed labels stay the same
    def set_skin(self, skin: str) -> None:
        self.skin = theme.set_current(skin)
        self._settings["skin"] = self.skin
        self._save_settings()
        css = theme.stylesheet(self.skin)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(css)
        self.setStyleSheet(css)
        for b in (self.skin_button, self.help_button, self.contribute_button, self.about_button):
            b.graphicsEffect().setColor(QColor(*map(int, theme.colors()["SHADOW"].split(","))))
        self._refresh_skin_button()
        ticks = [b.isChecked() for b in self.tick_boxes]
        self.rebuild()  # redraws the preview card shadows; keep the pharmacist's ticks
        if len(ticks) == len(self.tick_boxes):
            for b, on in zip(self.tick_boxes, ticks):
                b.setChecked(on)

    def toggle_skin(self) -> None:
        self.set_skin("glass" if self.skin == "dark" else "dark")

    def _refresh_skin_button(self) -> None:
        dark = self.skin == "dark"
        self.skin_button.setIcon(icon("sun" if dark else "moon", "#FFFFFF", 22))
        self.skin_button.setToolTip("Switch to light glass" if dark else "Switch to dark glass")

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
        path, _ = QFileDialog.getOpenFileName(self, "Open MyPhIS label PDF", "", "PDF files (*.pdf)")
        if path:
            self.open_pdf(Path(path))

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        files = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if len(files) != 1:
            self._status("Please drop one PDF at a time (one patient), to avoid mixing up medicines.", "error")
            return
        if not files[0].lower().endswith(".pdf"):
            self._status("That isn't a PDF. Drop the label PDF saved from MyPhIS.", "error")
            return
        self.open_pdf(Path(files[0]))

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
        self._malay_indications = set()
        self._placed = []
        self._clear_previews()
        self.unverified_banner.hide()
        self.print_button.setEnabled(False)
        self.drop_zone.set_loaded(None)
        self.close_button.hide()
        self.toast.show_message("", "")
        self.message.setText(EMPTY_TEXT)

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
            contents = build_labels(self._labels, lang, layout, self.table, self.pictogram_set,
                                    frozenset(self._malay_indications))
        except UnknownPhrases as e:
            self._status(f"{len(e.missing)} item(s) need a translation before printing.", "warn")
            self._ask_unknown(e.missing)
            return
        except Exception as e:  # never leave the pharmacist with a stale screen
            self._status(f"Something went wrong building the labels ({type(e).__name__}). "
                         "Nothing will be printed.", "error")
            return
        try:
            self._placed = layout_labels(contents, self.label_size, self.tag_style)
        except DoesNotFit as e:
            self._placed = []
            self._status(f"{e}. Try the 9 × 6 cm label or the standard layout.", "error")
            return
        self.tick_boxes = []
        self._cards = [self._card(p, i) for i, p in enumerate(self._placed)]
        self._reflow()
        self._empty.hide()
        self._scroll.show()
        self.unverified_banner.setVisible(any(p.unverified for p in self._placed))
        n_med, n_lab = len(self._labels), len(self._placed)
        self.preview_meta.show()
        self.preview_meta.setText(f"{n_med} medicine{'s' if n_med != 1 else ''} · {n_lab} label"
                                  f"{'s' if n_lab != 1 else ''} · {self.size_box._group.checkedButton().text()}")
        self._refresh_zoom_bar()
        if self._malay_indications:
            self._status("Ready to print. What the medicine is for is in Malay for now: add a translation "
                         "later in Contribute.", "ok")
        else:
            self._status("Ready to print. Check the preview, and untick any label you don't need.", "ok")
        self.select_all_button.show(); self.select_none_button.show()
        self._update_print_button()

    def selected_labels(self) -> list:
        return [p for p, b in zip(self._placed, self.tick_boxes) if b.isChecked()]

    def select_all(self, on: bool) -> None:
        for b in self.tick_boxes:
            b.setChecked(on)

    def _update_print_button(self) -> None:
        n = len(self.selected_labels())
        total = len(self._placed)
        if n == total:
            self.print_button.setText(f"  Print {n} label{'s' if n != 1 else ''}")
        else:
            self.print_button.setText(f"  Print {n} of {total} labels")
        self.print_button.setEnabled(n > 0)

    def _preview_width(self) -> tuple[int, int]:
        """(columns, card width). Fit: two columns whenever the window is wide enough, cards scaled to fit.
        Zoomed: the card is zoom% of the label's real size, two columns if they fit, else one (scrolls)."""
        sp = self._preview_layout.spacing()
        avail = self._scroll.viewport().width() - 12
        if self._zoom is not None:
            width = round(self._label_width_mm() * SCREEN_PT_PER_MM * self._zoom / 100)
            return (2 if 2 * width + sp <= avail else 1), width
        two = (avail - sp) // 2
        if two >= PREVIEW_MIN_W:
            return 2, min(PREVIEW_MAX_W, two)
        return 1, max(160, min(PREVIEW_MAX_W, avail))

    def _reflow(self) -> None:
        self._layout_cards()
        self._refresh_zoom_bar()

    def _layout_cards(self) -> None:
        cards = getattr(self, "_cards", [])
        if not cards:
            return
        cols, width = self._preview_width()
        if (cols, width) == getattr(self, "_cols", None) and self._preview_layout.count() == len(cards):
            return
        self._cols = (cols, width)
        for c in cards:
            self._preview_layout.removeWidget(c)
            self._set_card_image(c, width)
        for i, c in enumerate(cards):
            self._preview_layout.addWidget(c, i // cols, i % cols)
        self._preview_host.adjustSize()

    def _set_card_image(self, card: QWidget, width: int) -> None:
        """Show the label `width` points wide. Shrinking uses the sharp 300 dpi drawing; when zoomed past
        it, the label is drawn again at the zoomed resolution, so text never turns blurry."""
        dpr = self.devicePixelRatioF()
        px = round(width * dpr)
        img = card.preview_image
        if px > img.width():
            hi = getattr(card, "preview_hi", None)
            if hi is None or hi.width() < px:
                dpi = px / (card.placed.size.width / 25.4)
                hi = card.preview_hi = render_preview(card.placed, dpi)
            img = hi
        if img.width() != px:
            img = img.scaledToWidth(px, Qt.TransformationMode.SmoothTransformation)
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(dpr)
        lbl = card.preview_label
        lbl.setPixmap(pm)
        lbl.setFixedSize(round(pm.width() / dpr), round(pm.height() / dpr))

    # zoom (display only: never changes what is printed)
    def _zoom_bar(self) -> QFrame:
        bar = QFrame(); bar.setObjectName("ZoomBar")
        h = QHBoxLayout(bar); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(4)

        def btn(text: str, tip: str, slot, name="ZoomButton") -> QPushButton:
            b = QPushButton(text); b.setObjectName(name); b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor); b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(slot); h.addWidget(b)
            return b

        self.zoom_out_button = btn("\u2212", "Zoom out (Ctrl + minus, or Ctrl + mouse wheel)", self.zoom_out)
        self.zoom_label = QLabel(); self.zoom_label.setObjectName("ZoomLevel")
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.zoom_label.setMinimumWidth(self.zoom_label.fontMetrics().horizontalAdvance("400%") + 14)
        self.zoom_label.setToolTip("Preview size. 100% is about the real label size. Printing is not affected.")
        h.addWidget(self.zoom_label)
        self.zoom_in_button = btn("+", "Zoom in (Ctrl + plus, or Ctrl + mouse wheel)", self.zoom_in)
        self.zoom_fit_button = btn("Fit", "Fit the labels to the preview (Ctrl + 0)", self.zoom_fit, "ZoomFit")
        self.zoom_fit_button.setCheckable(True)
        bar.hide()
        return bar

    def _label_width_mm(self) -> float:
        return self._placed[0].size.width if self._placed else self.label_size.width

    def zoom_percent(self) -> int:
        """The zoom level shown to the user (in Fit mode, what Fit works out to)."""
        if self._zoom is not None:
            return self._zoom
        shown = getattr(self, "_cols", None) or self._preview_width()  # what is on screen now
        return round(shown[1] / (self._label_width_mm() * SCREEN_PT_PER_MM) * 100)

    def set_zoom(self, zoom: int | None, anchor=None) -> None:
        """zoom: a value from ZOOM_STEPS, or None to fit the preview panel. `anchor` is a point in the
        scroll viewport that should stay over the same part of the labels (the mouse, for the wheel)."""
        if zoom is not None:
            zoom = min(ZOOM_STEPS, key=lambda z: abs(z - zoom))
        if zoom == self._zoom:
            return
        bars = self._scroll.horizontalScrollBar(), self._scroll.verticalScrollBar()
        vp = self._scroll.viewport()
        ax, ay = (anchor.x(), anchor.y()) if anchor is not None else (vp.width() / 2, vp.height() / 2)
        old_w, old_h = max(1, self._preview_host.width()), max(1, self._preview_host.height())
        fx, fy = (bars[0].value() + ax) / old_w, (bars[1].value() + ay) / old_h
        self._zoom = zoom
        self._settings["preview_zoom"] = "fit" if zoom is None else zoom
        self._save_settings()
        self._reflow()

        def restore():
            bars[0].setValue(round(fx * self._preview_host.width() - ax))
            bars[1].setValue(round(fy * self._preview_host.height() - ay))
        restore()
        QTimer.singleShot(0, restore)  # again once the scroll area has taken the new size

    def zoom_in(self) -> None:
        if self._cards_shown():
            now = self.zoom_percent()
            self.set_zoom(next((z for z in ZOOM_STEPS if z > now), ZOOM_STEPS[-1]))

    def zoom_out(self) -> None:
        if self._cards_shown():
            now = self.zoom_percent()
            self.set_zoom(next((z for z in reversed(ZOOM_STEPS) if z < now), ZOOM_STEPS[0]))

    def zoom_fit(self) -> None:
        self.set_zoom(None)

    def _cards_shown(self) -> bool:
        return bool(getattr(self, "_cards", []))

    def _refresh_zoom_bar(self) -> None:
        if not hasattr(self, "zoom_bar"):
            return
        shown = self._cards_shown()
        self.zoom_bar.setVisible(shown)
        if not shown:
            return
        # narrow window: the zoom buttons go under the medicine count rather than squeeze it
        m = self._preview_area.layout().contentsMargins()
        avail = self._preview_area.width() - m.left() - m.right()
        need = (self.preview_meta.fontMetrics().horizontalAdvance(self.preview_meta.text())
                + self._meta_row.spacing() + self.zoom_bar.sizeHint().width())
        want = QBoxLayout.Direction.LeftToRight if need <= avail else QBoxLayout.Direction.TopToBottom
        if self._meta_row.direction() != want:
            self._meta_row.setDirection(want)
        now = self.zoom_percent()
        self.zoom_label.setText(f"{now}%")
        self.zoom_fit_button.setChecked(self._zoom is None)
        self.zoom_out_button.setEnabled(now > ZOOM_STEPS[0])
        self.zoom_in_button.setEnabled(now < ZOOM_STEPS[-1])

    def _wheel_zoom(self, e) -> bool:
        """Ctrl + wheel zooms, one step per wheel notch (touchpads add up their small steps)."""
        if not (e.modifiers() & Qt.KeyboardModifier.ControlModifier) or not self._cards_shown():
            return False
        self._wheel_delta += e.angleDelta().y()
        while abs(self._wheel_delta) >= 120:
            step = 1 if self._wheel_delta > 0 else -1
            self._wheel_delta -= 120 * step
            now = self.zoom_percent()
            z = (next((z for z in ZOOM_STEPS if z > now), ZOOM_STEPS[-1]) if step > 0
                 else next((z for z in reversed(ZOOM_STEPS) if z < now), ZOOM_STEPS[0]))
            self.set_zoom(z, e.position().toPoint())
        return True

    def eventFilter(self, obj, e):
        if obj is self._scroll.viewport() and e.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self._reflow)
        if obj is self._scroll.viewport() and e.type() == QEvent.Type.Wheel and self._wheel_zoom(e):
            return True
        return super().eventFilter(obj, e)

    def _card(self, placed, i: int) -> QWidget:
        card = QWidget()
        v = QVBoxLayout(card); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(6)
        lay = self.layout_box.currentData()
        n = (i // 2 + 1, i % 2 + 1) if lay is Layout.LOW_VISION else (i + 1, None)
        tick = QCheckBox(f"Medicine {n[0]}" + (f" · label {n[1]} of 2" if n[1] else ""))
        tick.setObjectName("Tick")
        tick.setChecked(True)
        tick.setCursor(Qt.CursorShape.PointingHandCursor)
        tick.toggled.connect(lambda _=False: self._update_print_button())
        self.tick_boxes.append(tick)
        v.addWidget(tick)
        lbl = QLabel()
        card.preview_label, card.preview_image, card.placed = lbl, render_preview(placed, PREVIEW_RENDER_DPI), placed
        self._set_card_image(card, self._preview_width()[1])
        lbl.setStyleSheet("background:white; border-radius: 4px;")
        shadow = QGraphicsDropShadowEffect(lbl)
        shadow.setBlurRadius(28); shadow.setOffset(0, 6); shadow.setColor(QColor(*map(int, theme.colors()["CARD_SHADOW"].split(","))))
        lbl.setGraphicsEffect(shadow)
        lbl.mousePressEvent = lambda e, t=tick: t.toggle()  # click the label to tick/untick it
        lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        v.addWidget(lbl)
        return card

    def _ask_unknown(self, missing) -> None:
        d = UnknownPhrasesDialog(missing, self.table, self)
        self.unknown_dialog = d
        d.accepted.connect(lambda: self._save_unknown(d))
        d.malay_requested.connect(self._print_malay_for_now)
        d.rejected.connect(lambda: self._status(
            "Printing needs a translation for every item. Choose another language or add the translation.",
            "warn"))
        d.open()

    def _print_malay_for_now(self, keys: list[str]) -> None:
        self._malay_indications |= {norm(k) for k in keys}
        self.unknown_dialog = None
        self.rebuild()

    def set_tag_style(self, which: str) -> None:
        self.tag_style = which
        self._settings["indication_tag"] = which
        self._save_settings()
        self.rebuild()

    def _contains_patient_details(self, text: str) -> bool:
        t = " ".join(text.split()).casefold()
        for lab in self._labels:
            for v in (lab.patient_name, lab.ic_number, lab.ref_no):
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
        self.preview_meta.setText(""); self.preview_meta.hide()
        self.tick_boxes = []
        self._refresh_zoom_bar()
        if hasattr(self, "select_all_button"):
            self.select_all_button.hide(); self.select_none_button.hide()
        self.print_button.setText("  Print labels")
        self._scroll.hide()
        self._empty.show()

    def preview_count(self) -> int:
        return self._preview_layout.count()

    reload_table = None  # set by app: returns a fresh PhraseTable after an update

    def show_help(self) -> None:
        from .help_dialog import HelpDialog
        HelpDialog(self).exec()

    def show_contribute(self) -> None:
        from .contribute_dialog import ContributeDialog
        ContributeDialog(self.table, self).exec()
        self.rebuild()

    # pictogram set: LabelKita's own, or the USP set this pharmacy imported itself
    def _show_picto_set(self) -> None:
        self.picto_box.blockSignals(True)
        self.picto_box.setCurrentIndex([v for v, *_ in PICTO_SETS].index(self.pictogram_set))
        self.picto_box.blockSignals(False)

    def _refresh_usp_button(self) -> None:
        self.usp_button.setText("Re-import USP set" if usp.installed() else "Import USP set…")
        self.usp_button.setToolTip(f"USP Pictograms: {usp.LICENCE_URL}")

    def set_pictogram_set(self, which: str) -> None:
        if which == "usp" and not usp.installed() and not self.import_usp():
            which = "ours"
        self.pictogram_set = which
        self._settings["pictogram_set"] = which
        self._save_settings()
        self._show_picto_set()
        self.rebuild()

    def usp_notice_box(self):
        from .usp_notice_dialog import UspNoticeDialog
        return UspNoticeDialog(USP_NOTICE.format(url=usp.LICENCE_URL), usp.LICENCE_URL, parent=self)

    def _accept_usp_notice(self) -> bool:
        box = self.usp_notice_box()
        return box.exec() == QDialog.DialogCode.Accepted

    def _choose_usp_zip(self) -> str:
        path, _ = QFileDialog.getOpenFileName(self, "Choose the USP pictogram GIF zip", "", "Zip files (*.zip)")
        return path

    def import_usp(self) -> bool:
        """Ask for the licence, then copy the USP GIFs onto this computer. True when the set is ready."""
        if not self._accept_usp_notice():
            return False
        path = self._choose_usp_zip()
        if not path:
            return False
        try:
            n = usp.import_zip(Path(path))
        except usp.ImportFailed as e:
            self._status(str(e), "error")
            return False
        self._refresh_usp_button()
        self._status(f"USP set imported ({n} pictograms), kept on this computer only.", "ok")
        if self.pictogram_set == "usp":
            self.rebuild()
        return True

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
        chosen = self.selected_labels()
        if not chosen:
            return
        printer = self.choose_printer()
        if printer is None:
            return
        _print_labels(chosen, printer)
        self._status(f"Sent {len(chosen)} label(s) to the printer.", "ok")

    def closeEvent(self, e):
        self.close_document()
        super().closeEvent(e)
