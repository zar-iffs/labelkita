"""Visual style for the whole app: calm clinical palette, generous spacing, one accent colour."""
from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase

from ..layout import FONT_DIR

BG = "#F3F5F8"
SURFACE = "#FFFFFF"
BORDER = "#E2E7ED"
TEXT = "#16202C"
MUTED = "#5E6B7A"
PRIMARY = "#0B5D6B"
PRIMARY_HOVER = "#094E5A"
PRIMARY_SOFT = "#E7F3F5"
PREVIEW_BG = "#E9EDF2"

STYLESHEET = f"""
* {{ color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#Header {{ background: {SURFACE}; border-bottom: 1px solid {BORDER}; }}
QLabel#AppTitle {{ font-size: 17px; font-weight: 700; }}
QLabel#AppSubtitle {{ color: {MUTED}; font-size: 12px; }}
QLabel#Badge {{ background: {PRIMARY_SOFT}; color: {PRIMARY}; border-radius: 10px; padding: 3px 10px;
               font-size: 11px; font-weight: 600; }}
QWidget#Sidebar {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
QLabel#SectionTitle {{ color: {MUTED}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
QFrame#DropZone {{ background: #FAFBFC; border: 1.5px dashed #B9C3CE; border-radius: 12px; }}
QFrame#DropZone:hover {{ border-color: {PRIMARY}; background: {PRIMARY_SOFT}; }}
QFrame#DropZone[loaded="true"] {{ border: 1.5px solid {PRIMARY}; background: {PRIMARY_SOFT}; }}
QLabel#DropTitle {{ font-size: 13px; font-weight: 600; }}
QLabel#DropHint {{ color: {MUTED}; font-size: 11px; }}
QPushButton#Option {{ text-align: left; background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px;
                     padding: 9px 12px; font-size: 13px; }}
QPushButton#Option:hover {{ border-color: #A9B6C3; }}
QPushButton#Option:checked {{ border: 1.5px solid {PRIMARY}; background: {PRIMARY_SOFT}; }}
QLabel#OptionTitle {{ font-size: 13px; font-weight: 600; background: transparent; }}
QLabel#OptionSub {{ font-size: 11px; color: {MUTED}; background: transparent; }}
QPushButton#Segment {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 7px 10px; font-size: 12px; }}
QPushButton#Segment:checked {{ background: {PRIMARY}; color: white; border-color: {PRIMARY}; font-weight: 600; }}
QPushButton#Primary {{ background: {PRIMARY}; color: white; border: none; border-radius: 10px; padding: 12px;
                      font-size: 14px; font-weight: 700; }}
QPushButton#Primary:hover {{ background: {PRIMARY_HOVER}; }}
QPushButton#Primary:disabled {{ background: #C5CDD6; color: #F4F6F8; }}
QPushButton#Ghost {{ background: transparent; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 14px;
                    font-size: 12px; }}
QPushButton#Ghost:hover {{ background: {BG}; }}
QPushButton#Link {{ background: transparent; border: none; color: {PRIMARY}; font-size: 11px; font-weight: 600;
                   padding: 0; }}
QLabel#Status {{ border-radius: 8px; padding: 9px 11px; font-size: 12px; background: {BG}; color: {MUTED}; }}
QLabel#Status[kind="ok"] {{ background: #ECFDF3; color: #05603A; }}
QLabel#Status[kind="error"] {{ background: #FEF3F2; color: #B42318; }}
QLabel#Status[kind="warn"] {{ background: #FFF7E0; color: #7A5300; }}
QLabel#Banner {{ background: #FFF7E0; color: #7A5300; border: 1px solid #F5DFA0; border-radius: 10px;
                padding: 9px 12px; font-size: 12px; }}
QWidget#PreviewArea, QScrollArea#PreviewScroll, QWidget#PreviewHost {{ background: {PREVIEW_BG}; border: none; }}
QLabel#PreviewTitle {{ font-size: 15px; font-weight: 700; }}
QLabel#PreviewMeta {{ color: {MUTED}; font-size: 12px; }}
QLabel#Empty {{ color: {MUTED}; font-size: 13px; }}
QLabel#Caption {{ color: {MUTED}; font-size: 11px; }}
QLineEdit {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 9px; }}
QLineEdit:focus {{ border-color: {PRIMARY}; }}
QGroupBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; margin-top: 14px;
            padding: 12px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; }}
QDialogButtonBox QPushButton, QDialog QPushButton {{ background: {SURFACE}; border: 1px solid {BORDER};
            border-radius: 8px; padding: 7px 16px; }}
QDialog QPushButton:default {{ background: {PRIMARY}; color: white; border-color: {PRIMARY}; font-weight: 600; }}
QDialog QPushButton:disabled {{ color: #A0AAB5; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px; }}
QScrollBar::handle:vertical {{ background: #C3CCD6; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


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
