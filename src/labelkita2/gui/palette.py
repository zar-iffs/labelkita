"""LabelKita 2.0 colours, taken from its logo: sunset amber #F59E2B to deep red #C8283A on cream #FDEBD6.

Only the app's screens change; printed labels are always black on white. The red carries buttons, links
and ticks (white on it reads at 5.5:1). Amber is too pale for white text (2.1:1), so on light screens it
is decoration only (header line, drop frame); on dark screens it is the link colour.
Errors use a plum tint so they don't look like ordinary red controls.
tests/test_labelkita2_theme.py checks every pair (WCAG)."""
from __future__ import annotations

from labelkita.gui import theme

DEFAULT_SKIN = "glass"  # light
LOGO_AMBER, LOGO_RED, LOGO_CREAM = "#F59E2B", "#C8283A", "#FDEBD6"

_OVER = {
    "glass": dict(
        TEXT="#33181A", MUTED="#5A3B3A", HINT="#75524F",
        ACCENT=LOGO_RED, ACCENT_DARK="#9E1C2C", ACCENT_HOVER="#D63B45", ACCENT_LIGHT="#D2362F",
        ACCENT_LIGHT_HOVER="#DB4A3A", ACCENT_LINK="#B01F31", ACCENT_DISABLED="rgba(105, 66, 64, 0.88)",
        ACCENT_TINT="rgba(253, 235, 214, 0.9)", ACCENT_DECOR=LOGO_AMBER,
        CARD="rgba(255, 255, 255, 0.78)", CARD_BORDER="rgba(240, 214, 190, 0.9)", SOFT="rgba(255, 255, 255, 0.76)",
        DASH="#B0714A", OPTION_HOVER_BORDER="#C98B62", LINE="#EBCFB8", SCROLL="rgba(110, 60, 50, 0.4)",
        OK_BG="rgba(222, 245, 230, 0.95)", OK="#12663E",
        ERR_BG="rgba(250, 226, 240, 0.97)", ERR="#8A1050",
        WARN_BG="rgba(255, 241, 205, 0.95)", WARN="#6E4300", WARN_BORDER="rgba(214, 160, 60, 0.9)",
        GRADIENT="qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFF8EE, stop:0.55 #FDF0E2, stop:1 #FBE5DC)",
        SHADOW="90, 40, 30, 55", CARD_SHADOW="90, 40, 30, 30",
        TOAST_BG="#FFFAF4",
    ),
    "dark": dict(
        TEXT="#FFF6EE", MUTED="#F0DACF", HINT="#D0ADA2",
        ACCENT=LOGO_RED, ACCENT_DARK="#A32030", ACCENT_HOVER="#D63B45", ACCENT_LIGHT="#D2362F",
        ACCENT_LIGHT_HOVER="#DB4A3A", ACCENT_LINK="#FFBE6B", ACCENT_DISABLED="rgba(130, 84, 80, 0.6)",
        ACCENT_TINT="rgba(245, 158, 43, 0.16)", ACCENT_DECOR=LOGO_AMBER,
        CARD="rgba(255, 240, 230, 0.045)", CARD_BORDER="rgba(255, 220, 190, 0.14)", DASH="rgba(245, 190, 130, 0.6)",
        OPTION_HOVER_BORDER="rgba(245, 190, 130, 0.7)", LINE="rgba(255, 220, 190, 0.18)", TOOLTIP="#3A1D1C",
        SCROLL="rgba(234, 207, 196, 0.4)",
        ERR_BG="rgba(220, 70, 150, 0.22)", ERR="#FFA6D2",
        GRADIENT="qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #170B0B, stop:0.55 #1F0F0F, stop:1 #21100F)",
        TOAST_BG="#3A2220",
    ),
}
SKINS = {k: {**theme.SKINS[k], **v} for k, v in _OVER.items()}


def colors(skin: str | None = None) -> dict[str, str]:
    return dict(SKINS[skin or theme.current()])
