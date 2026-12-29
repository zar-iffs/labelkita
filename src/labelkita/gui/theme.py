"""Two skins: light glass (default) and dark glass. Only the app's screens change; printed labels never do."""
from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase

from ..layout import FONT_DIR

DEFAULT_SKIN = "glass"

SKINS: dict[str, dict[str, str]] = {
    # calm indigo: pale, soft backdrop, near-opaque white cards, indigo accent (text/icons AA or better)
    "glass": dict(
        TEXT="#1C2140",
        ICON_FG="#FFFFFF",
        MUTED="#464D6E",
        HINT="#5F6685",
        ACCENT="#5451C8",
        ACCENT_DARK="#4542A4",
        ACCENT_HOVER="#6966CF",
        ACCENT_LIGHT="#6360D2",
        ACCENT_LIGHT_HOVER="#716DDC",
        ACCENT_LINK="#5451C8",
        ACCENT_DISABLED="rgba(84, 81, 200, 0.35)",
        ACCENT_TINT="rgba(234, 234, 248, 0.9)",
        CARD="rgba(255, 255, 255, 0.72)",
        CARD_BORDER="rgba(255, 255, 255, 0.9)",
        SOFT="rgba(255, 255, 255, 0.76)",
        HOVER="rgba(255, 255, 255, 0.92)",
        DASH="#A8AECA",
        OPTION_HOVER_BORDER="#9BA1BD",
        LINE="#C9CEE8",
        INPUT="rgba(255, 255, 255, 0.96)",
        TICK_BG="rgba(255, 255, 255, 0.95)",
        ICON_BORDER="rgba(255, 255, 255, 0.55)",
        TOOLTIP="white",
        SCROLL="rgba(70, 77, 110, 0.35)",
        OK_BG="rgba(220, 247, 232, 0.9)",
        OK="#14784A",
        ERR_BG="rgba(255, 233, 237, 0.95)",
        ERR="#B42036",
        WARN_BG="rgba(255, 243, 214, 0.95)",
        WARN="#7A4A00",
        WARN_BORDER="rgba(230, 195, 120, 0.8)",
        GRADIENT="qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #E3E9F8, stop:0.55 #E9E7F7, stop:1 #F0E9F6)",
        SHADOW="40, 50, 80, 55",
        CARD_SHADOW="30, 40, 70, 30",
        TOAST_BG="#F8F8FD",
        TOAST_OK_BG="#E6F8EE",
        TOAST_ERR_BG="#FFEEF1",
        TOAST_WARN_BG="#FFF5DC",
    ),
    "dark": dict(
        TEXT="#F7F8FF",
        ICON_FG="#FFFFFF",
        MUTED="#CDD1EC",
        HINT="#A0A6CE",
        ACCENT="#5A56DC",
        ACCENT_DARK="#4A47B4",
        ACCENT_HOVER="#6A67E0",
        ACCENT_LIGHT="#6864E4",
        ACCENT_LIGHT_HOVER="#7773EC",
        ACCENT_LINK="#B7B0FF",
        ACCENT_DISABLED="rgba(90, 86, 220, 0.3)",
        ACCENT_TINT="rgba(183, 176, 255, 0.16)",
        CARD="rgba(255, 255, 255, 0.06)",
        CARD_BORDER="rgba(255, 255, 255, 0.11)",
        SOFT="rgba(255, 255, 255, 0.06)",
        HOVER="rgba(255, 255, 255, 0.11)",
        DASH="rgba(205, 209, 236, 0.45)",
        OPTION_HOVER_BORDER="rgba(205, 209, 236, 0.6)",
        LINE="rgba(255, 255, 255, 0.16)",
        INPUT="rgba(255, 255, 255, 0.07)",
        TICK_BG="rgba(255, 255, 255, 0.09)",
        ICON_BORDER="rgba(255, 255, 255, 0.18)",
        TOOLTIP="#262A52",
        SCROLL="rgba(205, 209, 236, 0.35)",
        OK_BG="rgba(40, 160, 100, 0.20)",
        OK="#7BE0A8",
        ERR_BG="rgba(230, 60, 90, 0.20)",
        ERR="#FF9AAB",
        WARN_BG="rgba(240, 170, 60, 0.18)",
        WARN="#FFD08A",
        WARN_BORDER="rgba(240, 180, 90, 0.45)",
        GRADIENT="qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0C0F20, stop:0.55 #111329, stop:1 #171329)",
        SHADOW="0, 0, 0, 120",
        CARD_SHADOW="0, 0, 0, 100",
        TOAST_BG="#292B3E",
        TOAST_OK_BG="#1D3A33",
        TOAST_ERR_BG="#3E2230",
        TOAST_WARN_BG="#3B3226",
    ),
}

SKIN_NAMES = {"glass": "Light glass", "dark": "Dark glass"}

# RULE (do not break): a :hover/:checked/:default/... state may change colours and borders only, never
# font, font-size, font-weight, padding or margin. Qt sizes a widget from its normal state, so a state that
# makes the text bolder or bigger is drawn wider than the widget and gets cut off (v0.1.3: the bold default
# button "I accept, choose the zip"). tests/test_ui_fit.py checks this rule.
# Sidebar type scale (keep to these three sizes): 15 px bold = step headings and Print; 14 px = what you choose
# (drop zone and tiles bold, option names semibold); 12 px = everything secondary (notes, switches, links, hints).
_TEMPLATE = """
* {{ color: {TEXT}; }}
QWidget#Root, QScrollArea#RootScroll, QDialog {{ background: {GRADIENT}; }}
QFrame#Glass {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 18px; }}
QLabel {{ background: transparent; }}

QLabel#AppTitle {{ font-size: 21px; font-weight: 800; }}
QLabel#AppSubtitle {{ color: {MUTED}; font-size: 12px; }}
QLabel#Badge {{ color: {MUTED}; font-size: 12px; }}
QPushButton#IconButton {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT_LIGHT}, stop:1 {ACCENT});
                         border: 1px solid {ICON_BORDER}; border-radius: 14px; }}
QPushButton#IconButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT_LIGHT_HOVER}, stop:1 {ACCENT_HOVER}); }}
QPushButton#IconButton:pressed {{ background: {ACCENT_DARK}; }}
QCheckBox#Tick {{ color: {MUTED}; font-size: 12px; font-weight: 700; spacing: 8px; }}
QCheckBox#Tick:checked {{ color: {TEXT}; }}
QCheckBox#Tick::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1.5px solid {DASH};
                            background: {TICK_BG}; }}
QCheckBox#Tick::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url(CHECK_ICON); }}

QLabel#StepNum {{ background: {ACCENT}; color: white; border-radius: 12px; font-size: 12px; font-weight: 700; }}
QLabel#StepTitle {{ font-size: 15px; font-weight: 700; }}
QLabel#SectionTitle {{ color: {MUTED}; font-size: 12px; font-weight: 600; }}

QFrame#DropZone {{ background: {SOFT}; border: 2px dashed {DASH}; border-radius: 14px; }}
QFrame#DropZone:hover {{ border-color: {ACCENT}; background: {HOVER}; }}
QFrame#DropZone[loaded="true"] {{ border: 2px solid {ACCENT}; background: {ACCENT_TINT}; }}
QLabel#DropTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#DropHint {{ color: {MUTED}; font-size: 12px; }}

QPushButton#Option {{ text-align: left; background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 12px; }}
QPushButton#Option:hover {{ background: {HOVER}; border-color: {OPTION_HOVER_BORDER}; }}
QPushButton#Option:checked {{ border: 2px solid {ACCENT}; background: {ACCENT_TINT}; }}
QLabel#OptionTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#OptionSub {{ font-size: 12px; color: {MUTED}; }}
QPushButton#Segment {{ background: transparent; border: none; border-radius: 8px; padding: 6px 12px;
                      font-size: 12px; font-weight: 600; color: {MUTED}; }}
QPushButton#Segment:hover {{ background: {HOVER}; color: {TEXT}; }}
QPushButton#Segment:checked {{ background: {ACCENT}; color: white; }}
QWidget#Segmented {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 11px; }}
QPushButton#Tile {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 12px; }}
QPushButton#Tile:hover {{ background: {HOVER}; border-color: {OPTION_HOVER_BORDER}; }}
QPushButton#Tile:checked {{ border: 2px solid {ACCENT}; background: {ACCENT_TINT}; }}
QPushButton#Tile:disabled {{ background: transparent; border: 1px dashed {DASH}; }}
QLabel#TileTitle:disabled, QLabel#TileSub:disabled {{ color: {HINT}; }}
QLabel#TileTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#TileSub {{ font-size: 12px; color: {MUTED}; }}
QLabel#TileNote {{ font-size: 12px; color: {MUTED}; }}
QFrame#OptionsCard {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 14px; }}
QLabel#OptionsSummary {{ font-size: 12px; color: {MUTED}; }}
QLabel#RowLabel {{ font-size: 14px; font-weight: 600; }}
QLabel#RowNote {{ font-size: 12px; color: {MUTED}; }}
QPushButton#SmallLink {{ background: transparent; border: none; padding: 0; text-align: left; color: {ACCENT_LINK};
                        font-size: 12px; font-weight: 600; }}
QPushButton#SmallLink:hover {{ text-decoration: underline; }}

QPushButton#Primary {{ background: {ACCENT}; color: white; border: none; border-radius: 14px; padding: 12px;
                      font-size: 15px; font-weight: 700; }}
QPushButton#Primary[slim="true"] {{ padding: 8px; }}
QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#Primary:pressed {{ background: {ACCENT_DARK}; }}
QPushButton#Primary:disabled {{ background: {ACCENT_DISABLED}; color: rgba(255, 255, 255, 0.9); }}
QPushButton#PrimarySmall {{ background: {ACCENT}; color: white; border: none; border-radius: 10px; padding: 9px 16px;
                           font-weight: 700; }}
QPushButton#PrimarySmall:disabled {{ background: {ACCENT_DISABLED}; }}
QPushButton#ZoomButton, QPushButton#ZoomFit {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 8px;
                                              font-size: 14px; font-weight: 800; min-width: 28px; min-height: 26px;
                                              padding: 0 8px; }}
QPushButton#ZoomFit {{ font-size: 12px; }}
QPushButton#ZoomButton:hover, QPushButton#ZoomFit:hover {{ background: {HOVER}; border-color: {OPTION_HOVER_BORDER}; }}
QPushButton#ZoomButton:disabled {{ color: {HINT}; }}
QPushButton#ZoomFit:checked {{ background: {ACCENT}; color: white; border-color: {ACCENT}; }}
QLabel#ZoomLevel {{ color: {MUTED}; font-size: 12px; font-weight: 700; }}
QPushButton#Link {{ background: transparent; border: none; color: {ACCENT_LINK}; font-size: 12px; font-weight: 600; }}

QFrame#Toast {{ border-radius: 10px; background: {SOFT}; border: 1px solid {CARD_BORDER}; }}
QFrame#Toast[kind="ok"] {{ background: {OK_BG}; border-color: {OK_BG}; }}
QFrame#Toast[kind="error"] {{ background: {ERR_BG}; border-color: {ERR}; }}
QFrame#Toast[kind="warn"] {{ background: {WARN_BG}; border-color: {WARN_BORDER}; }}
QLabel#Status {{ font-size: 12px; color: {MUTED}; }}
QLabel#IdleNote {{ font-size: 12px; color: {HINT}; }}
QLabel#Status[kind="ok"] {{ color: {OK}; }}
QLabel#Status[kind="error"] {{ color: {ERR}; }}
QLabel#Status[kind="warn"] {{ color: {WARN}; }}
QPushButton#ToastClose {{ background: transparent; border: none; color: {MUTED}; font-size: 16px; font-weight: 700;
                         padding: 0; }}
QPushButton#ToastClose:hover {{ color: {TEXT}; }}
QLabel#UpdateStatus {{ color: {MUTED}; border-radius: 10px; padding: 8px 10px; }}
QLabel#UpdateStatus[kind="ok"] {{ background: {OK_BG}; color: {OK}; }}
QLabel#UpdateStatus[kind="error"] {{ background: {ERR_BG}; color: {ERR}; }}
QLabel#Banner {{ background: {WARN_BG}; color: {WARN}; border: 1px solid {WARN_BORDER};
                border-radius: 12px; padding: 9px 12px; font-size: 12px; }}

QScrollArea#PreviewScroll, QWidget#PreviewHost, QScrollArea#SideScroll, QWidget#SideHost {{ background: transparent; border: none; }}
QLabel#PreviewTitle {{ font-size: 15px; font-weight: 700; }}
QLabel#PreviewMeta {{ color: {MUTED}; font-size: 13px; font-weight: 600; }}
QLabel#Empty {{ color: {MUTED}; font-size: 14px; }}
QLabel#Caption {{ color: {MUTED}; font-size: 12px; font-weight: 600; }}

QLabel#DialogHeading {{ font-size: 19px; font-weight: 800; }}
QLabel#DialogSub {{ font-size: 14px; font-weight: 700; margin-top: 6px; }}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#HelpCard {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 12px; padding: 10px 12px; }}
QScrollArea#DialogScroll, QWidget#DialogHost {{ background: transparent; border: none; }}
QLineEdit, QComboBox {{ background: {INPUT}; border: 1px solid {LINE}; border-radius: 9px; padding: 7px 9px; }}
QLineEdit:focus, QComboBox:focus {{ border: 1.5px solid {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {TOOLTIP}; selection-background-color: {ACCENT}; }}
QGroupBox {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 12px; margin-top: 14px;
            padding: 12px; font-weight: 700; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; }}
QDialog QPushButton {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 10px; padding: 8px 16px;
                      font-weight: 700; }}
QDialog QPushButton:hover {{ background: {HOVER}; }}
QDialog QPushButton:default {{ background: {ACCENT}; color: white; border-color: {ACCENT}; }}
QDialog QPushButton:disabled {{ color: {HINT}; }}
QToolTip {{ background: {TOOLTIP}; color: {TEXT}; border: 1px solid {LINE}; padding: 4px 6px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px; }}
QScrollBar::handle:vertical {{ background: {SCROLL}; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 4px; }}
QScrollBar::handle:horizontal {{ background: {SCROLL}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
"""

_CHECK_ICON = (FONT_DIR.parent / "data" / "ui" / "check.svg").as_posix()
_current = DEFAULT_SKIN


def colors(skin: str | None = None) -> dict[str, str]:
    c = dict(SKINS[skin or _current])
    return c


def stylesheet(skin: str = DEFAULT_SKIN, palette: dict[str, str] | None = None) -> str:
    """palette: other colours for the same skin (LabelKita 2.0 has its own)."""
    return _TEMPLATE.format(**(palette or colors(skin))).replace("CHECK_ICON", _CHECK_ICON)


def current() -> str:
    return _current


def set_current(skin: str) -> str:
    global _current
    _current = skin if skin in SKINS else DEFAULT_SKIN
    return _current


STYLESHEET = stylesheet(DEFAULT_SKIN)

# kept for older imports
TEXT, MUTED, HINT, ACCENT = (SKINS["glass"][k] for k in ("TEXT", "MUTED", "HINT", "ACCENT"))


def ui_font() -> QFont:
    for f in sorted(FONT_DIR.glob("NotoSans-*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    f = QFont()
    f.setFamilies(["Noto Sans", "Segoe UI", "Noto Sans CJK SC", "Noto Sans Tamil"])
    f.setPointSizeF(10)
    return f


def apply(app, skin: str = DEFAULT_SKIN) -> None:
    app.setStyle("Fusion")
    app.setFont(ui_font())
    app.setStyleSheet(stylesheet(set_current(skin)))
