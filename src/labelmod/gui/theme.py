"""Glass skin: soft blue-to-lilac backdrop, frosted white cards, indigo accent."""
from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase

from ..layout import FONT_DIR

TEXT = "#1C223E"
MUTED = "#50587A"
HINT = "#828AA5"
ACCENT = "#5856D6"
ACCENT_DARK = "#403EB4"
ACCENT_HOVER = "#6C6AE6"
ACCENT_TINT = "rgba(236, 236, 255, 0.85)"
CARD = "rgba(255, 255, 255, 0.60)"
CARD_BORDER = "rgba(255, 255, 255, 0.85)"
SOFT = "rgba(255, 255, 255, 0.62)"
HOVER = "rgba(255, 255, 255, 0.85)"
LINE = "#CED4F0"
GRADIENT = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #BCD6FF, stop:0.55 #DCD6FB, stop:1 #EED4FA)"

STYLESHEET = f"""
* {{ color: {TEXT}; }}
QWidget#Root, QDialog {{ background: {GRADIENT}; }}
QFrame#Glass {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 18px; }}
QLabel {{ background: transparent; }}

QLabel#Logo {{ background: {ACCENT}; border-radius: 12px; color: white; font-size: 20px; font-weight: 800; }}
QLabel#AppTitle {{ font-size: 21px; font-weight: 800; }}
QLabel#AppSubtitle {{ color: {MUTED}; font-size: 12px; }}
QLabel#Badge {{ color: {MUTED}; font-size: 12px; }}
QPushButton#IconButton {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8C7CFF, stop:1 {ACCENT});
                         border: 1px solid rgba(255, 255, 255, 0.55); border-radius: 14px; }}
QPushButton#IconButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #9D90FF, stop:1 {ACCENT_HOVER}); }}
QPushButton#IconButton:pressed {{ background: {ACCENT_DARK}; }}
QCheckBox#Tick {{ color: {MUTED}; font-size: 12px; font-weight: 700; spacing: 8px; }}
QCheckBox#Tick:checked {{ color: {TEXT}; }}
QCheckBox#Tick::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1.5px solid #A9B0E0;
                            background: rgba(255, 255, 255, 0.9); }}
QCheckBox#Tick::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT};
                                    image: url(CHECK_ICON); }}

QLabel#StepNum {{ background: {ACCENT}; color: white; border-radius: 13px; font-size: 13px; font-weight: 800; }}
QLabel#StepTitle {{ font-size: 15px; font-weight: 700; }}
QLabel#SectionTitle {{ color: {MUTED}; font-size: 12px; font-weight: 600; }}

QFrame#DropZone {{ background: {SOFT}; border: 2px dashed #A9B0E0; border-radius: 14px; }}
QFrame#DropZone:hover {{ border-color: {ACCENT}; background: {HOVER}; }}
QFrame#DropZone[loaded="true"] {{ border: 2px solid {ACCENT}; background: {ACCENT_TINT}; }}
QLabel#DropTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#DropHint {{ color: {MUTED}; font-size: 12px; }}

QPushButton#Option {{ text-align: left; background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 12px; }}
QPushButton#Option:hover {{ background: {HOVER}; border-color: #A0A8DC; }}
QPushButton#Option:checked {{ border: 2px solid {ACCENT}; background: {ACCENT_TINT}; }}
QLabel#OptionTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#OptionSub {{ font-size: 12px; color: {MUTED}; }}
QPushButton#Segment {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; padding: 8px 10px; font-size: 13px; }}
QPushButton#Segment:hover {{ background: {HOVER}; }}
QPushButton#Segment:checked {{ background: {ACCENT}; color: white; border-color: {ACCENT}; font-weight: 700; }}

QPushButton#Primary {{ background: {ACCENT}; color: white; border: none; border-radius: 14px; padding: 14px;
                      font-size: 16px; font-weight: 800; }}
QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#Primary:pressed {{ background: {ACCENT_DARK}; }}
QPushButton#Primary:disabled {{ background: rgba(88, 86, 214, 0.35); color: rgba(255, 255, 255, 0.9); }}
QPushButton#PrimarySmall {{ background: {ACCENT}; color: white; border: none; border-radius: 10px; padding: 9px 16px;
                           font-weight: 700; }}
QPushButton#PrimarySmall:disabled {{ background: rgba(88, 86, 214, 0.35); }}
QPushButton#Link {{ background: transparent; border: none; color: {ACCENT}; font-size: 12px; font-weight: 700; }}

QLabel#Status {{ border-radius: 10px; padding: 10px 12px; font-size: 12px; background: {SOFT}; color: {MUTED}; }}
QLabel#Status[kind="ok"] {{ background: rgba(220, 247, 232, 0.9); color: #14874E; }}
QLabel#Status[kind="error"] {{ background: rgba(255, 233, 237, 0.95); color: #C4243C; }}
QLabel#Status[kind="warn"] {{ background: rgba(255, 243, 214, 0.95); color: #8A5200; }}
QLabel#Banner {{ background: rgba(255, 243, 214, 0.95); color: #8A5200; border: 1px solid rgba(240, 200, 120, 0.8);
                border-radius: 12px; padding: 9px 12px; font-size: 12px; }}

QScrollArea#PreviewScroll, QWidget#PreviewHost {{ background: transparent; border: none; }}
QLabel#PreviewTitle {{ font-size: 15px; font-weight: 700; }}
QLabel#PreviewMeta {{ color: {MUTED}; font-size: 13px; font-weight: 600; }}
QLabel#Empty {{ color: {MUTED}; font-size: 14px; }}
QLabel#Caption {{ color: {MUTED}; font-size: 12px; font-weight: 600; }}

QLabel#DialogHeading {{ font-size: 19px; font-weight: 800; }}
QLabel#DialogSub {{ font-size: 14px; font-weight: 700; margin-top: 6px; }}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#HelpCard {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 12px; padding: 10px 12px; }}
QScrollArea#DialogScroll, QWidget#DialogHost {{ background: transparent; border: none; }}
QLineEdit, QComboBox {{ background: rgba(251, 251, 255, 0.95); border: 1px solid {LINE}; border-radius: 9px;
                       padding: 7px 9px; }}
QLineEdit:focus, QComboBox:focus {{ border: 1.5px solid {ACCENT}; }}
QGroupBox {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 12px; margin-top: 14px;
            padding: 12px; font-weight: 700; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; }}
QDialog QPushButton {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 10px; padding: 8px 16px; }}
QDialog QPushButton:hover {{ background: {HOVER}; }}
QDialog QPushButton:default {{ background: {ACCENT}; color: white; border-color: {ACCENT}; font-weight: 700; }}
QDialog QPushButton:disabled {{ color: {HINT}; }}
QToolTip {{ background: white; color: {TEXT}; border: 1px solid {LINE}; padding: 4px 6px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px; }}
QScrollBar::handle:vertical {{ background: rgba(80, 88, 122, 0.35); border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 4px; }}
QScrollBar::handle:horizontal {{ background: rgba(80, 88, 122, 0.35); border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
""".replace("CHECK_ICON", (FONT_DIR.parent / "data" / "ui" / "check.svg").as_posix())


def ui_font() -> QFont:
    for f in sorted(FONT_DIR.glob("NotoSans-*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    f = QFont()
    f.setFamilies(["Noto Sans", "Segoe UI", "Noto Sans CJK SC", "Noto Sans Tamil"])
    f.setPointSizeF(10)
    return f


def apply(app) -> None:
    app.setStyle("Fusion")
    app.setFont(ui_font())
    app.setStyleSheet(STYLESHEET)
