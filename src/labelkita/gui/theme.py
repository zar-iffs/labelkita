"""Two skins: light glass (default) and dark glass. Only the app's screens change; printed labels never do."""
from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase

from ..layout import FONT_DIR

DEFAULT_SKIN = "glass"

SKINS: dict[str, dict[str, str]] = {
    # soft blue-to-lilac backdrop, frosted white cards, indigo accent
    "glass": dict(
        TEXT="#1C223E", MUTED="#50587A", HINT="#828AA5",
        ACCENT="#5856D6", ACCENT_DARK="#403EB4", ACCENT_HOVER="#6C6AE6", ACCENT_LIGHT="#8C7CFF",
        ACCENT_LIGHT_HOVER="#9D90FF", ACCENT_DISABLED="rgba(88, 86, 214, 0.35)",
        ACCENT_TINT="rgba(236, 236, 255, 0.85)",
        CARD="rgba(255, 255, 255, 0.60)", CARD_BORDER="rgba(255, 255, 255, 0.85)",
        SOFT="rgba(255, 255, 255, 0.62)", HOVER="rgba(255, 255, 255, 0.85)",
        DASH="#A9B0E0", OPTION_HOVER_BORDER="#A0A8DC", LINE="#CED4F0",
        INPUT="rgba(251, 251, 255, 0.95)", TICK_BG="rgba(255, 255, 255, 0.9)",
        ICON_BORDER="rgba(255, 255, 255, 0.55)", TOOLTIP="white",
        SCROLL="rgba(80, 88, 122, 0.35)",
        OK_BG="rgba(220, 247, 232, 0.9)", OK="#14874E",
        ERR_BG="rgba(255, 233, 237, 0.95)", ERR="#C4243C",
        WARN_BG="rgba(255, 243, 214, 0.95)", WARN="#8A5200", WARN_BORDER="rgba(240, 200, 120, 0.8)",
        GRADIENT="qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #BCD6FF, stop:0.55 #DCD6FB, stop:1 #EED4FA)",
        SHADOW="64, 62, 180, 90", CARD_SHADOW="40, 44, 110, 45",
        TOAST_BG="#F6F6FF", TOAST_OK_BG="#E6F8EE", TOAST_ERR_BG="#FFEEF1", TOAST_WARN_BG="#FFF5DC",
    ),
    # deep navy-to-plum backdrop, smoked glass cards, brighter indigo accent
    "dark": dict(
        TEXT="#ECEEFF", MUTED="#AEB4DA", HINT="#7D85AD",
        ACCENT="#6E6AF5", ACCENT_DARK="#5552D8", ACCENT_HOVER="#8783FF", ACCENT_LIGHT="#9C8CFF",
        ACCENT_LIGHT_HOVER="#ADA0FF", ACCENT_DISABLED="rgba(110, 106, 245, 0.30)",
        ACCENT_TINT="rgba(124, 120, 255, 0.20)",
        CARD="rgba(255, 255, 255, 0.07)", CARD_BORDER="rgba(255, 255, 255, 0.14)",
        SOFT="rgba(255, 255, 255, 0.06)", HOVER="rgba(255, 255, 255, 0.12)",
        DASH="rgba(174, 180, 218, 0.45)", OPTION_HOVER_BORDER="rgba(174, 180, 218, 0.6)",
        LINE="rgba(255, 255, 255, 0.18)",
        INPUT="rgba(255, 255, 255, 0.08)", TICK_BG="rgba(255, 255, 255, 0.10)",
        ICON_BORDER="rgba(255, 255, 255, 0.22)", TOOLTIP="#23264A",
        SCROLL="rgba(174, 180, 218, 0.35)",
        OK_BG="rgba(40, 160, 100, 0.20)", OK="#7BE0A8",
        ERR_BG="rgba(230, 60, 90, 0.20)", ERR="#FF9AAB",
        WARN_BG="rgba(240, 170, 60, 0.18)", WARN="#FFD08A", WARN_BORDER="rgba(240, 180, 90, 0.45)",
        GRADIENT="qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0E1433, stop:0.55 #1E1A4A, stop:1 #3A1D55)",
        SHADOW="0, 0, 0, 120", CARD_SHADOW="0, 0, 0, 110",
        TOAST_BG="#262A52", TOAST_OK_BG="#1D3A45", TOAST_ERR_BG="#41213F", TOAST_WARN_BG="#3E3138",
    ),
}

SKIN_NAMES = {"glass": "Light glass", "dark": "Dark glass"}

# RULE (do not break): a :hover/:checked/:default/... state may change colours and borders only, never
# font, font-size, font-weight, padding or margin. Qt sizes a widget from its normal state, so a state that
# makes the text bolder or bigger is drawn wider than the widget and gets cut off (v0.1.3: the bold default
# button "I accept, choose the zip"). tests/test_ui_fit.py checks this rule.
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

QLabel#StepNum {{ background: {ACCENT}; color: white; border-radius: 12px; font-size: 12px; font-weight: 800; }}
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
QPushButton#Segment {{ background: transparent; border: none; border-radius: 8px; padding: 6px 10px;
                      font-size: 12px; font-weight: 700; color: {MUTED}; }}
QPushButton#Segment:hover {{ background: {HOVER}; color: {TEXT}; }}
QPushButton#Segment:checked {{ background: {ACCENT}; color: white; }}
QWidget#Segmented {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 11px; }}
QPushButton#Tile {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 12px; }}
QPushButton#Tile:hover {{ background: {HOVER}; border-color: {OPTION_HOVER_BORDER}; }}
QPushButton#Tile:checked {{ border: 2px solid {ACCENT}; background: {ACCENT_TINT}; }}
QPushButton#Tile:disabled {{ background: transparent; border: 1px dashed {DASH}; }}
QLabel#TileTitle:disabled, QLabel#TileSub:disabled {{ color: {HINT}; }}
QLabel#TileTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#TileSub {{ font-size: 11px; color: {MUTED}; }}
QLabel#TileNote {{ font-size: 12px; color: {MUTED}; }}
QFrame#OptionsCard {{ background: {SOFT}; border: 1px solid {CARD_BORDER}; border-radius: 14px; }}
QLabel#OptionsSummary {{ font-size: 12px; color: {MUTED}; }}
QLabel#RowLabel {{ font-size: 13px; font-weight: 700; }}
QPushButton#SmallLink {{ background: transparent; border: none; padding: 0; text-align: left; color: {ACCENT_LINK};
                        font-size: 11px; font-weight: 600; }}
QPushButton#SmallLink:hover {{ text-decoration: underline; }}

QPushButton#Primary {{ background: {ACCENT}; color: white; border: none; border-radius: 14px; padding: 12px;
                      font-size: 16px; font-weight: 800; }}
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
QPushButton#Link {{ background: transparent; border: none; color: {ACCENT_LINK}; font-size: 12px; font-weight: 700; }}

QFrame#Toast {{ border-radius: 10px; background: {SOFT}; border: 1px solid {CARD_BORDER}; }}
QFrame#Toast[kind="ok"] {{ background: {OK_BG}; border-color: {OK_BG}; }}
QFrame#Toast[kind="error"] {{ background: {ERR_BG}; border-color: {ERR}; }}
QFrame#Toast[kind="warn"] {{ background: {WARN_BG}; border-color: {WARN_BORDER}; }}
QLabel#Status {{ font-size: 12px; color: {MUTED}; }}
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
    # links sit on the card, so on dark glass they need the lighter accent to stay readable
    c["ACCENT_LINK"] = c["ACCENT_LIGHT_HOVER"] if (skin or _current) == "dark" else c["ACCENT"]
    return c


def stylesheet(skin: str = DEFAULT_SKIN) -> str:
    return _TEMPLATE.format(**colors(skin)).replace("CHECK_ICON", _CHECK_ICON)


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
