"""LabelKita 2.0 look: its own logo colours (palette.py) on LabelKita's styles, plus styles for its own widgets.

RULE (as in labelkita.gui.theme): a :hover/:checked/:disabled state may change colours and borders
only, never font size, weight, padding or margin (Qt sizes widgets from the normal state)."""
from __future__ import annotations

from labelkita.gui import theme

from .palette import colors

_EXTRA = """
QFrame#K2Header {{ background: {SOFT}; border: none; border-bottom: 2px solid {ACCENT_DECOR}; }}
QLabel#K2Name {{ font-size: 18px; font-weight: 800; }}
QLabel#K2Version {{ font-size: 18px; font-weight: 800; color: {ACCENT_LINK}; }}
QLabel#K2Tagline {{ font-size: 13px; color: {MUTED}; }}
QLabel#K2Chip {{ font-size: 12px; color: {OK}; background: {OK_BG}; border-radius: 12px; padding: 4px 12px; }}
QPushButton#K2Icon {{ background: {SOFT}; border: 1px solid {LINE}; border-radius: 10px; }}
QPushButton#K2Icon:hover {{ background: {HOVER}; border-color: {ACCENT}; }}
QScrollArea#K2Scroll, QWidget#K2Host {{ background: transparent; border: none; }}
QFrame#K2Card {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 18px; }}
QLabel#K2Eyebrow {{ font-size: 12px; font-weight: 700; color: {ACCENT_LINK}; }}
QLabel#K2Title {{ font-size: 24px; font-weight: 800; }}
QLabel#K2Body {{ font-size: 14px; color: {MUTED}; }}
QLabel#K2StepNum {{ background: {ACCENT_TINT}; color: {ACCENT_LINK}; border-radius: 14px; font-size: 13px;
                   font-weight: 700; }}
QLabel#K2StepTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#K2StepText {{ font-size: 13px; color: {MUTED}; }}
QFrame#K2Drop {{ background: {SOFT}; border: 2px dashed {DASH}; border-radius: 16px; }}
QFrame#K2Drop:hover {{ border-color: {ACCENT}; background: {HOVER}; }}
QLabel#K2DropBadge {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT_LIGHT}, stop:1 {ACCENT});
                     border-radius: 20px; }}
QLabel#K2DropTitle {{ font-size: 22px; font-weight: 800; }}
QLabel#K2DropHint {{ font-size: 14px; color: {MUTED}; }}
QLabel#K2Steps {{ font-size: 13px; color: {MUTED}; }}
QLabel#K2Quiet {{ font-size: 12px; color: {HINT}; }}
QLabel#K2Small {{ font-size: 12px; color: {MUTED}; }}
QPushButton#K2Link {{ background: transparent; border: none; padding: 2px 0; color: {ACCENT_LINK}; font-size: 13px;
                     font-weight: 700; text-align: left; }}
QPushButton#K2Link:hover {{ text-decoration: underline; }}
QPushButton#K2QuietLink {{ background: transparent; border: none; padding: 2px 0; color: {MUTED}; font-size: 13px;
                          font-weight: 700; }}
QPushButton#K2QuietLink:hover {{ color: {TEXT}; }}
QFrame#K2Bar {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 14px; }}
QLabel#K2Patient {{ font-size: 14px; font-weight: 700; }}
QLabel#K2Counts {{ font-size: 14px; color: {MUTED}; }}
QFrame#K2Medicine {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 16px; }}
QLabel#K2Num {{ background: {ACCENT_TINT}; color: {ACCENT_LINK}; border-radius: 12px; font-size: 12px; font-weight: 700; }}
QLabel#K2Drug {{ font-size: 14px; font-weight: 700; }}
QLabel#NoPictureFlag {{ background: {WARN_BG}; color: {WARN}; border: 1px solid {WARN_BORDER}; border-radius: 10px;
                       padding: 5px 10px; font-size: 12px; }}
QLabel#MessageStrip {{ border-radius: 10px; padding: 8px 12px; font-size: 13px; background: {SOFT}; }}
QLabel#MessageStrip[kind="ok"] {{ background: {OK_BG}; color: {OK}; }}
QLabel#MessageStrip[kind="error"] {{ background: {ERR_BG}; color: {ERR}; }}
QLabel#MessageStrip[kind="warn"] {{ background: {WARN_BG}; color: {WARN}; }}
QFrame#K2Foot {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 16px; }}
QLabel#K2TickCount {{ font-size: 13px; }}
QPushButton#PrintButton, QPushButton#K2Primary {{ background: {ACCENT}; color: white; border: none; border-radius: 12px;
                          padding: 11px 22px; font-size: 15px; font-weight: 700; }}
QPushButton#PrintButton:hover, QPushButton#K2Primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#PrintButton:pressed, QPushButton#K2Primary:pressed {{ background: {ACCENT_DARK}; }}
QPushButton#PrintButton:disabled {{ background: {ACCENT_DISABLED}; color: rgba(255, 255, 255, 0.9); }}
QLabel#K2RowName {{ font-size: 14px; font-weight: 700; }}
QLabel#K2RowNote {{ font-size: 12px; color: {MUTED}; }}
QFrame#K2Rule {{ background: {LINE}; border: none; max-height: 1px; min-height: 1px; }}
"""


def stylesheet(skin: str) -> str:
    return theme.stylesheet(skin, colors(skin)) + _EXTRA.format(**colors(skin))


def apply(app, skin: str) -> None:
    theme.apply(app, skin)  # fonts, Fusion style, and sets the current skin
    app.setStyleSheet(stylesheet(theme.current()))
