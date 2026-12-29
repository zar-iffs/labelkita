"""LabelKita 2.0 uses its logo's colours, light by default, and stays readable in both modes (WCAG):
text 7:1, small grey text, links and message text 4.5:1, button edges and frames 3:1."""
import re

import pytest

from labelkita2.gui import palette, style
from labelkita2.gui.logo import LOGO_SVG
from test_theme_contrast import _hex, _over, _ratio


def _on(color, under):
    return _over(color, under) if color.startswith("rgba") else _hex(color)


def test_logo_colours_and_light_default():
    svg = LOGO_SVG.read_text()
    assert palette.LOGO_AMBER in svg and palette.LOGO_RED in svg and palette.LOGO_CREAM in svg
    assert palette.DEFAULT_SKIN == "glass"
    for skin in palette.SKINS:
        assert palette.colors(skin)["ACCENT"] == palette.LOGO_RED
        assert "#5451C8" not in style.stylesheet(skin) and "#5A56DC" not in style.stylesheet(skin)  # old indigo


@pytest.mark.parametrize("skin", list(palette.SKINS))
def test_contrast(skin):
    c = palette.colors(skin)
    backdrops = [_hex(h) for h in re.findall(r"#[0-9A-Fa-f]{6}", c["GRADIENT"])]
    cards = [_on(c[k], b) for b in backdrops for k in ("CARD", "SOFT", "HOVER")]
    surfaces = backdrops + cards + [_on(c["ACCENT_TINT"], s) for s in cards]
    for s in surfaces:
        for k, least in (("TEXT", 7), ("MUTED", 7), ("ACCENT_LINK", 4.5), ("HINT", 4.5), ("ACCENT", 3)):
            if k == "ACCENT" and s not in backdrops + cards[::3]:
                continue
            assert _ratio(_on(c[k], s), s) >= least, (k, s)
        for k in ("OK", "WARN", "ERR"):
            assert _ratio(_hex(c[k]), _on(c[k + "_BG"], s)) >= 4.5, k
        assert _ratio(_on(c["DASH"], s), s) >= 3
        disabled = _on(c["ACCENT_DISABLED"], s)
        assert _ratio(_over("rgba(255, 255, 255, 0.9)", disabled), disabled) >= 4.5
    for k in ("ACCENT", "ACCENT_LIGHT", "ACCENT_DARK", "ACCENT_HOVER"):
        assert _ratio((255, 255, 255), _hex(c[k])) >= 4.5, k
